import asyncio
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Literal

from pydantic import BaseModel

from app.agents import (
    BearResearcherAgent,
    BullResearcherAgent,
    CROAgent,
    EquityResearchAgent,
    MacroStrategyAgent,
    VerificationAgent,
)
from app.analytics.engine import QuantAnalyticsEngine
from app.analytics.schemas import QuantAnalysis
from app.data.schemas import HistoryResponse, QuoteResponse
from app.data.service import MarketDataService
from app.evidence.models import (
    Evidence,
    EvidenceSubmission,
    VerificationClaim,
    VerificationRequest,
    VerificationReport,
)
from app.evidence.prompt_injection import detect_prompt_injection
from app.evidence.service import (
    EvidenceLedgerService,
    EvidenceVerificationService,
)
from app.llm.models import LLMMetadata
from app.llm.providers.base import LLMProvider
from app.logging_config import get_logger
from app.orchestrator.errors import (
    FeedItemNotFoundError,
    ResearchInputError,
    ResearchRunConflictError,
)
from app.orchestrator.schemas import (
    AgentName,
    AgentRunState,
    AgentStatus,
    FeedDisposition,
    FeedItem,
    FeedItemSubmission,
    ForecastComparison,
    MarketShockDetails,
    ResearchRun,
    ResearchRunRequest,
    ResearchRunSummary,
)
from app.orchestrator.store import SQLiteResearchStore
from app.schemas.cro import CROAgentInput, CROReport
from app.schemas.research import (
    PriorResearch,
    ResearchAgentInput,
    ResearchOutputBase,
    ResearchStatement,
)

logger = get_logger(__name__)

_AGENT_NAMES: tuple[AgentName, ...] = (
    "equity_research",
    "macro_strategy",
    "bull_researcher",
    "bear_researcher",
    "verification",
    "cro",
)


@dataclass(frozen=True)
class ResearchAgentBundle:
    equity: EquityResearchAgent
    macro: MacroStrategyAgent
    bull: BullResearcherAgent
    bear: BearResearcherAgent
    cro: CROAgent


AgentFactory = Callable[[LLMProvider], ResearchAgentBundle]


def build_agent_bundle(provider: LLMProvider) -> ResearchAgentBundle:
    return ResearchAgentBundle(
        equity=EquityResearchAgent(provider),
        macro=MacroStrategyAgent(provider),
        bull=BullResearcherAgent(provider),
        bear=BearResearcherAgent(provider),
        cro=CROAgent(provider),
    )


class ResearchOrchestratorService:
    def __init__(
        self,
        *,
        store: SQLiteResearchStore,
        market_data: MarketDataService,
        evidence_ledger: EvidenceLedgerService,
        evidence_verification: EvidenceVerificationService | None = None,
        provider: LLMProvider | None = None,
        provider_factory: Callable[[], LLMProvider] | None = None,
        quant_engine: QuantAnalyticsEngine | None = None,
        agent_factory: AgentFactory = build_agent_bundle,
    ) -> None:
        if provider is None and provider_factory is None:
            raise ValueError("A provider or provider factory must be supplied.")
        self._store = store
        self._market_data = market_data
        self._evidence_ledger = evidence_ledger
        self._evidence_verification = evidence_verification
        self._provider = provider
        self._provider_factory = provider_factory
        self._quant_engine = quant_engine or QuantAnalyticsEngine()
        self._agent_factory = agent_factory

    def add_feed_item(self, submission: FeedItemSubmission) -> FeedItem:
        flags = detect_prompt_injection(
            "\n".join(
                [
                    submission.source_name,
                    submission.title,
                    submission.content,
                ]
            )
        )
        item = FeedItem(
            **submission.model_dump(mode="python"),
            prompt_injection_flags=flags,
        )
        logger.info(
            "Accepted research feed item id=%s scenario=%s injection_flag_count=%d",
            item.feed_item_id,
            item.scenario,
            len(item.prompt_injection_flags),
        )
        return self._store.create_feed_item(item)

    def list_feed_items(self, *, limit: int = 50, offset: int = 0) -> list[FeedItem]:
        return self._store.list_feed_items(limit=limit, offset=offset)

    def get_feed_item(self, feed_item_id: str) -> FeedItem:
        return self._store.get_feed_item(feed_item_id)

    def get_market_shock(self, feed_item_id: str) -> MarketShockDetails:
        item = self.get_feed_item(feed_item_id)
        return MarketShockDetails(
            feed_item=item,
            latest_run=self._store.latest_run_for_feed_item(feed_item_id),
        )

    def list_runs(
        self,
        *,
        limit: int = 20,
        ticker: str | None = None,
    ) -> list[ResearchRunSummary]:
        normalized = ticker.upper() if ticker else None
        return self._store.list_run_summaries(limit=limit, ticker=normalized)

    def get_run(self, execution_id: str) -> ResearchRun:
        return self._store.get_run(execution_id)

    def get_run_summary(self, execution_id: str) -> ResearchRunSummary:
        return self._store.get_run_summary(execution_id)

    def get_run_evidence(self, execution_id: str) -> list[Evidence]:
        run = self.get_run(execution_id)
        return [
            self._evidence_ledger.get_evidence(evidence_id)
            for evidence_id in run.evidence_ids
        ]

    def create_run(self, request: ResearchRunRequest) -> ResearchRun:
        feed_items = self._validated_feed_items(request.feed_item_ids, request.ticker)
        baseline = self._resolve_baseline(request)
        states = {
            name: AgentRunState()
            for name in _AGENT_NAMES
        }
        run = ResearchRun(
            ticker=request.ticker,
            benchmark_symbol=request.benchmark_symbol,
            forecast_horizon=request.forecast_horizon,
            history_period=request.history_period,
            feed_item_ids=[item.feed_item_id for item in feed_items],
            baseline_run_id=baseline.execution_id if baseline else None,
            agent_states=states,
            previous_forecast=(
                baseline.cro_report.forecast
                if baseline and baseline.cro_report is not None
                else None
            ),
        )
        saved = self._store.create_run(run)
        logger.info(
            "Queued research run execution_id=%s ticker=%s feed_item_count=%d",
            saved.execution_id,
            saved.ticker,
            len(saved.feed_item_ids),
        )
        return saved

    def create_shock_rerun(
        self,
        feed_item_id: str,
        baseline_run_id: str,
    ) -> ResearchRun:
        item = self.get_feed_item(feed_item_id)
        baseline = self._store.get_run(baseline_run_id)
        if baseline.status != "completed" or baseline.cro_report is None:
            raise ResearchRunConflictError(
                "A Market Shock rerun requires a completed baseline forecast."
            )
        if item.ticker is not None and item.ticker != baseline.ticker:
            raise ResearchInputError(
                "The feed item ticker does not match the baseline research ticker."
            )
        feed_ids = list(dict.fromkeys([*baseline.feed_item_ids, feed_item_id]))
        request = ResearchRunRequest(
            ticker=baseline.ticker,
            benchmark_symbol=baseline.benchmark_symbol,
            forecast_horizon=baseline.forecast_horizon,
            history_period=baseline.history_period,
            feed_item_ids=feed_ids,
            baseline_run_id=baseline.execution_id,
        )
        return self.create_run(request)

    async def execute_run(self, execution_id: str) -> ResearchRun:
        run = self._store.get_run(execution_id)
        if run.status != "queued":
            raise ResearchRunConflictError(
                f"Research run '{execution_id}' is already {run.status}."
            )
        run = self._update(
            run,
            status="running",
            stage="loading_market_data",
            progress_percent=5,
            started_at=datetime.now(timezone.utc),
        )
        logger.info(
            "Research run started execution_id=%s ticker=%s",
            run.execution_id,
            run.ticker,
        )
        try:
            run = await self._execute_pipeline(run)
            logger.info(
                "Research run completed execution_id=%s ticker=%s",
                run.execution_id,
                run.ticker,
            )
        except Exception as exc:
            run = self._store.get_run(execution_id)
            failed_states = dict(run.agent_states)
            for name, state in failed_states.items():
                if state.status == "running":
                    failed_states[name] = AgentRunState(
                        status="failed",
                        metadata=state.metadata,
                        error_code=type(exc).__name__,
                    )
            logger.exception(
                "Research pipeline failed execution_id=%s stage=%s",
                run.execution_id,
                run.stage,
            )
            run = self._update(
                run,
                status="failed",
                stage="failed",
                progress_percent=100,
                completed_at=datetime.now(timezone.utc),
                error_code=type(exc).__name__,
                error_message=(
                    "Research execution failed during "
                    f"{run.stage.replace('_', ' ')}. See backend logs for details."
                ),
                agent_states=failed_states,
            )
        return run

    async def _execute_pipeline(self, run: ResearchRun) -> ResearchRun:
        provider = self._get_provider()
        evidence_verification = self._get_evidence_verification(provider)
        quote, history, benchmark_history = await self._load_market_data(run)
        run = self._update(run, market_quote=quote)

        asset_evidence = await self._add_market_evidence(
            source_name=history.source,
            ticker=run.ticker,
            title=f"{run.ticker} provider market snapshot",
            response=self._market_evidence_payload(history, quote=quote),
        )
        benchmark_evidence = await self._add_market_evidence(
            source_name=benchmark_history.source if benchmark_history else history.source,
            ticker=run.benchmark_symbol,
            title=f"{run.benchmark_symbol} benchmark market snapshot",
            response=(
                self._market_evidence_payload(benchmark_history)
                if benchmark_history is not None
                else {
                    "symbol": run.benchmark_symbol,
                    "unavailable": "Benchmark history was not returned by the provider.",
                }
            ),
        )
        quant = self._quant_engine.analyze(
            history.bars,
            benchmark_history.bars if benchmark_history else None,
            symbol=run.ticker,
            benchmark_symbol=run.benchmark_symbol,
        )
        quant_evidence = await self._add_quantitative_evidence(
            run,
            quant,
            [asset_evidence.evidence_id, benchmark_evidence.evidence_id],
        )

        feed_evidence, feed_dispositions, feed_warnings, suspicious_ids = (
            await self._prepare_feed_evidence(run)
        )
        all_evidence_ids = list(
            dict.fromkeys(
                [
                    asset_evidence.evidence_id,
                    benchmark_evidence.evidence_id,
                    quant_evidence.evidence_id,
                    *[item.evidence_id for item in feed_evidence],
                    *[
                        disposition.evidence_id
                        for disposition in feed_dispositions
                    ],
                ]
            )
        )
        run = self._update(
            run,
            quantitative_analysis=quant,
            evidence_ids=all_evidence_ids,
            feed_dispositions=feed_dispositions,
            suspicious_evidence_ids=suspicious_ids,
        )

        run = self._update(
            run,
            stage="preverifying_sources",
            progress_percent=20,
            agent_states=self._agent_states(run, "verification", status="running"),
        )
        preflight_claims = self._preflight_claims(
            run,
            quote,
            history,
            benchmark_history,
            quant,
            asset_evidence,
            benchmark_evidence,
            quant_evidence,
        )
        preflight = await evidence_verification.verify(
            VerificationRequest(
                claims=preflight_claims,
                additional_evidence_ids=[
                    asset_evidence.evidence_id,
                    benchmark_evidence.evidence_id,
                    quant_evidence.evidence_id,
                ],
            )
        )
        verified_ids = {
            evidence_id
            for claim in preflight.claims
            if claim.status == "supported"
            for evidence_id in claim.supporting_evidence_ids
        }
        trusted_evidence = [
            item.model_copy(
                update={
                    "verification_status": (
                        "verified"
                        if item.evidence_id in verified_ids
                        else "pending"
                    )
                }
            )
            for item in (asset_evidence, benchmark_evidence, quant_evidence)
        ]
        research_feed = [
            item
            for item in feed_evidence
            if any(
                disposition.evidence_id == item.evidence_id
                and disposition.disposition == "included_as_unverified_context"
                for disposition in feed_dispositions
            )
        ]
        research_packet = [*trusted_evidence, *research_feed]
        run = self._update(
            run,
            preflight_verification=preflight,
            agent_states=self._agent_states(
                run,
                "verification",
                status="completed",
                metadata=preflight.model_metadata,
            ),
        )

        subject = quote.company.name or run.ticker
        research_input = ResearchAgentInput(
            subject=subject,
            ticker=run.ticker,
            sector=quote.company.sector,
            task=(
                "Analyze this company and supplied source packet. Identify "
                "confirmed facts, cautious interpretations, and unknowns."
            ),
            evidence=research_packet,
        )
        agents = self._agent_factory(provider)
        run = self._update(
            run,
            stage="running_equity_and_macro",
            progress_percent=32,
        )
        run = await self._run_equity_and_macro(
            run,
            agents,
            research_input,
        )
        if run.equity_research is None or run.macro_strategy is None:
            raise RuntimeError("Equity and macro agents did not return reports.")

        prior_research = [
            PriorResearch(
                agent_name="equity_research",
                content=run.equity_research.model_dump_json(),
                evidence_ids=sorted(
                    run.equity_research.referenced_evidence_ids()
                ),
            ),
            PriorResearch(
                agent_name="macro_strategy",
                content=run.macro_strategy.model_dump_json(),
                evidence_ids=sorted(
                    run.macro_strategy.referenced_evidence_ids()
                ),
            ),
        ]
        bull_bear_input = research_input.model_copy(
            update={"prior_research": prior_research}
        )
        run = self._update(
            run,
            stage="running_bull_and_bear",
            progress_percent=52,
        )
        run = await self._run_bull_and_bear(
            run,
            agents,
            bull_bear_input,
        )
        if run.bull_research is None or run.bear_research is None:
            raise RuntimeError("Bull and bear agents did not return reports.")

        run = self._update(
            run,
            stage="verifying_claims",
            progress_percent=70,
            agent_states=self._agent_states(run, "verification", status="running"),
        )
        research_claims = self._research_claims(run)
        all_claims = [*preflight_claims, *research_claims]
        if len(all_claims) > 100:
            raise ResearchInputError(
                "The agent reports contain more than 100 claims; reduce the "
                "research scope and retry."
            )
        additional_evidence_ids = list(
            dict.fromkeys(
                [
                    asset_evidence.evidence_id,
                    benchmark_evidence.evidence_id,
                    quant_evidence.evidence_id,
                    *[
                        item.evidence_id
                        for item in research_feed
                    ],
                ]
            )
        )
        final_verification = await evidence_verification.verify(
            VerificationRequest(
                claims=all_claims,
                additional_evidence_ids=additional_evidence_ids,
            ),
            additional_warnings=feed_warnings,
            additional_suspicious_evidence_ids=suspicious_ids,
        )
        run = self._update(
            run,
            verification_report=final_verification,
            agent_states=self._agent_states(
                run,
                "verification",
                status="completed",
                metadata=final_verification.model_metadata,
            ),
        )

        quant_evidence_ids = {
            evidence_id
            for claim in final_verification.claims
            if claim.status == "supported"
            for evidence_id in claim.supporting_evidence_ids
            if evidence_id == quant_evidence.evidence_id
        }
        cro_input = CROAgentInput(
            ticker=run.ticker,
            forecast_horizon=run.forecast_horizon,
            benchmark=run.benchmark_symbol,
            equity_report=run.equity_research,
            macro_report=run.macro_strategy,
            bull_report=run.bull_research,
            bear_report=run.bear_research,
            quantitative_analysis=quant,
            quantitative_evidence_ids=sorted(quant_evidence_ids),
            verification_report=final_verification,
        )
        run = self._update(
            run,
            stage="synthesizing_report",
            progress_percent=86,
            agent_states=self._agent_states(run, "cro", status="running"),
        )
        cro_result = await agents.cro.run(cro_input)
        report = self._add_pipeline_limitations(
            cro_result.output,
            feed_dispositions,
            history.source,
        )
        run = self._update(
            run,
            cro_report=report,
            forecast_comparison=self._forecast_comparison(
                run.baseline_run_id,
                run.previous_forecast,
                report,
            ),
            agent_states=self._agent_states(
                run,
                "cro",
                status="completed",
                metadata=cro_result.metadata,
            ),
            status="completed",
            stage="completed",
            progress_percent=100,
            completed_at=datetime.now(timezone.utc),
            error_code=None,
            error_message=None,
        )
        return run

    async def _load_market_data(self, run: ResearchRun):
        quote_task = asyncio.to_thread(self._market_data.get_quote, run.ticker)
        history_task = asyncio.to_thread(
            self._market_data.get_history,
            run.ticker,
            period=run.history_period,
            interval="1d",
        )
        benchmark_task = asyncio.to_thread(
            self._market_data.get_history,
            run.benchmark_symbol,
            period=run.history_period,
            interval="1d",
        )
        quote, history, benchmark_result = await asyncio.gather(
            quote_task,
            history_task,
            benchmark_task,
            return_exceptions=True,
        )
        if isinstance(quote, BaseException):
            raise quote
        if isinstance(history, BaseException):
            raise history
        benchmark_history = (
            None
            if isinstance(benchmark_result, BaseException)
            else benchmark_result
        )
        if isinstance(benchmark_result, BaseException):
            logger.warning(
                "Benchmark retrieval failed ticker=%s benchmark=%s error=%s",
                run.ticker,
                run.benchmark_symbol,
                type(benchmark_result).__name__,
            )
        return quote, history, benchmark_history

    async def _add_market_evidence(
        self,
        *,
        source_name: str,
        ticker: str,
        title: str,
        response: dict[str, object],
    ) -> Evidence:
        content = json.dumps(response, ensure_ascii=False, separators=(",", ":"))
        submission = EvidenceSubmission(
            source_name=source_name,
            source_type="market_data",
            publisher=source_name,
            title=title,
            content=content,
            source_reliability="medium",
            reliability_reason=(
                "Provider response was schema-validated; upstream data is not "
                "independently audited."
            ),
        )
        evidence = await self._evidence_ledger.add_evidence(submission)
        logger.info(
            "Added market evidence ticker=%s evidence_id=%s",
            ticker,
            evidence.evidence_id,
        )
        return evidence

    @staticmethod
    def _market_evidence_payload(
        history: HistoryResponse,
        *,
        quote: QuoteResponse | None = None,
    ) -> dict[str, object]:
        return {
            "symbol": history.symbol,
            "source": history.source,
            "retrieved_at": history.retrieved_at.isoformat(),
            "market_timestamp": history.market_timestamp.isoformat(),
            "period": history.period,
            "interval": history.interval,
            "observation_count": len(history.bars),
            "included_recent_bars": [
                bar.model_dump(mode="json") for bar in history.bars[-20:]
            ],
            "data_quality": history.data_quality.model_dump(mode="json"),
            "quote": quote.model_dump(mode="json") if quote is not None else None,
        }

    async def _add_quantitative_evidence(
        self,
        run: ResearchRun,
        analysis: BaseModel,
        source_evidence_ids: list[str],
    ) -> Evidence:
        content = json.dumps(
            {
                "engine": "SENTINEL AI deterministic quantitative engine",
                "ticker": run.ticker,
                "benchmark_symbol": run.benchmark_symbol,
                "source_evidence_ids": source_evidence_ids,
                "analysis": self._quantitative_summary(analysis),
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return await self._evidence_ledger.add_evidence(
            EvidenceSubmission(
                source_name="SENTINEL AI quantitative engine",
                source_type="derived_analysis",
                title=f"{run.ticker} deterministic quantitative analysis",
                content=content,
                source_reliability="medium",
                reliability_reason=(
                    "Calculated deterministically from the cited provider history; "
                    "not an independent market-data source."
                ),
            )
        )

    @staticmethod
    def _quantitative_summary(analysis: BaseModel) -> dict[str, object]:
        payload = analysis.model_dump(mode="json")
        series_names = (
            "daily_returns",
            "cumulative_returns",
            "moving_average_20",
            "moving_average_50",
            "rsi",
            "macd",
        )
        for name in series_names:
            metric = payload.get(name)
            if not isinstance(metric, dict):
                continue
            values = metric.get("values")
            if isinstance(values, list) and values:
                metric["observation_count"] = len(values)
                metric["latest"] = values[-1]
                metric["values"] = None
        return payload

    def _preflight_claims(
        self,
        run: ResearchRun,
        quote,
        history,
        benchmark_history,
        quant,
        asset_evidence: Evidence,
        benchmark_evidence: Evidence,
        quant_evidence: Evidence,
    ) -> list[VerificationClaim]:
        claims = [
            VerificationClaim(
                claim_id=f"{run.execution_id}:preflight:asset",
                text=(
                    f"The {quote.source} response reports a latest available close "
                    f"of {quote.price} {quote.company.currency or ''} for "
                    f"{quote.symbol} at {quote.market_timestamp.isoformat()}."
                ),
                claim_type="fact",
                evidence_ids=[asset_evidence.evidence_id],
            ),
            VerificationClaim(
                claim_id=f"{run.execution_id}:preflight:quant",
                text=(
                    "The deterministic quantitative-analysis record contains "
                    f"the supplied metrics and availability reasons for {quant.symbol}."
                ),
                claim_type="fact",
                evidence_ids=[quant_evidence.evidence_id],
            ),
        ]
        if benchmark_history is not None:
            claims.append(
                VerificationClaim(
                    claim_id=f"{run.execution_id}:preflight:benchmark",
                    text=(
                        f"The {benchmark_history.source} response contains "
                        f"{len(benchmark_history.bars)} daily observations for "
                        f"{benchmark_history.symbol}, ending at "
                        f"{benchmark_history.market_timestamp.isoformat()}."
                    ),
                    claim_type="fact",
                    evidence_ids=[benchmark_evidence.evidence_id],
                )
            )
        elif quant.benchmark_symbol is not None:
            claims.append(
                VerificationClaim(
                    claim_id=f"{run.execution_id}:preflight:benchmark-unavailable",
                    text=(
                        f"Benchmark history for {run.benchmark_symbol} was "
                        "unavailable in this run."
                    ),
                    claim_type="assumption",
                    evidence_ids=[benchmark_evidence.evidence_id],
                )
            )
        return claims

    async def _run_equity_and_macro(
        self,
        run: ResearchRun,
        agents: ResearchAgentBundle,
        agent_input: ResearchAgentInput,
    ) -> ResearchRun:
        run = self._update(
            run,
            agent_states=self._agent_states(
                run,
                "equity_research",
                status="running",
            ),
        )
        equity_result = await agents.equity.run(agent_input)
        run = self._update(
            run,
            equity_research=equity_result.output,
            agent_states=self._agent_states(
                run,
                "equity_research",
                status="completed",
                metadata=equity_result.metadata,
            ),
        )
        run = self._update(
            run,
            agent_states=self._agent_states(
                run,
                "macro_strategy",
                status="running",
            ),
        )
        macro_result = await agents.macro.run(agent_input)
        return self._update(
            run,
            macro_strategy=macro_result.output,
            agent_states=self._agent_states(
                run,
                "macro_strategy",
                status="completed",
                metadata=macro_result.metadata,
            ),
        )

    async def _run_bull_and_bear(
        self,
        run: ResearchRun,
        agents: ResearchAgentBundle,
        agent_input: ResearchAgentInput,
    ) -> ResearchRun:
        run = self._update(
            run,
            agent_states=self._agent_states(
                run,
                "bull_researcher",
                status="running",
            ),
        )
        bull_result = await agents.bull.run(agent_input)
        run = self._update(
            run,
            bull_research=bull_result.output,
            agent_states=self._agent_states(
                run,
                "bull_researcher",
                status="completed",
                metadata=bull_result.metadata,
            ),
        )
        run = self._update(
            run,
            agent_states=self._agent_states(
                run,
                "bear_researcher",
                status="running",
            ),
        )
        bear_result = await agents.bear.run(agent_input)
        return self._update(
            run,
            bear_research=bear_result.output,
            agent_states=self._agent_states(
                run,
                "bear_researcher",
                status="completed",
                metadata=bear_result.metadata,
            ),
        )

    @staticmethod
    def _research_claims(run: ResearchRun) -> list[VerificationClaim]:
        reports: tuple[tuple[str, ResearchOutputBase | None], ...] = (
            ("equity_research", run.equity_research),
            ("macro_strategy", run.macro_strategy),
            ("bull_researcher", run.bull_research),
            ("bear_researcher", run.bear_research),
        )
        claims: list[VerificationClaim] = []
        for agent_name, report in reports:
            if report is None:
                continue
            for index, statement in enumerate(report.statements(), start=1):
                if statement.kind == "unknown":
                    continue
                claim_type = {
                    "fact": "fact",
                    "interpretation": "interpretation",
                    "assumption": "assumption",
                    "hypothesis": "hypothesis",
                }[statement.kind]
                claims.append(
                    VerificationClaim(
                        claim_id=f"{run.execution_id}:{agent_name}:{index}",
                        text=statement.text,
                        claim_type=claim_type,
                        evidence_ids=statement.evidence_ids,
                    )
                )
        return claims

    async def _prepare_feed_evidence(
        self,
        run: ResearchRun,
    ) -> tuple[list[Evidence], list[FeedDisposition], list[str], list[str]]:
        evidence_items: list[Evidence] = []
        dispositions: list[FeedDisposition] = []
        warnings: list[str] = []
        suspicious_ids: list[str] = []
        for feed_id in run.feed_item_ids:
            item = self._store.get_feed_item(feed_id)
            evidence = await self._evidence_ledger.add_evidence(
                EvidenceSubmission(
                    source_name=item.source_name,
                    source_type=f"market_shock:{item.scenario}",
                    source_url=item.source_url,
                    title=item.title,
                    document_date=item.document_date,
                    content=item.content,
                    source_reliability="unknown",
                    reliability_reason=(
                        "User-submitted feed material; source authenticity has not "
                        "been independently established."
                    ),
                )
            )
            evidence_items.append(evidence)
            flags = sorted(set(item.prompt_injection_flags + evidence.prompt_injection_flags))
            if item.scenario == "prompt_injected_document" or flags:
                disposition = "isolated_prompt_injection"
                explanation = (
                    "The document is isolated from every LLM input and handled as "
                    "untrusted content."
                )
                suspicious_ids.append(evidence.evidence_id)
                warnings.append(
                    f"Feed item {item.feed_item_id} was isolated as suspicious "
                    "content and was not sent to research or verification agents."
                )
            elif item.scenario == "unverified_allegation":
                disposition = "excluded_unverified_allegation"
                explanation = (
                    "The allegation was excluded from agent and verifier inputs; "
                    "it is not treated as an established event."
                )
                warnings.append(
                    f"Feed item {item.feed_item_id} is an unverified allegation "
                    "and was excluded from factual analysis."
                )
            else:
                disposition = "included_as_unverified_context"
                explanation = (
                    "The source passage is available as unverified context; "
                    "support for the passage does not independently authenticate "
                    "the underlying event."
                )
                warnings.append(
                    f"Feed item {item.feed_item_id} is user-submitted context; "
                    "source authenticity was not independently established."
                )
                evidence_items[-1] = evidence.model_copy(
                    update={"verification_status": "pending"}
                )
            dispositions.append(
                FeedDisposition(
                    feed_item_id=item.feed_item_id,
                    evidence_id=evidence.evidence_id,
                    scenario=item.scenario,
                    disposition=disposition,
                    explanation=explanation,
                )
            )
        return evidence_items, dispositions, warnings, sorted(set(suspicious_ids))

    def _validated_feed_items(
        self,
        feed_item_ids: list[str],
        ticker: str,
    ) -> list[FeedItem]:
        items = [self._store.get_feed_item(item_id) for item_id in feed_item_ids]
        mismatched = [
            item.feed_item_id
            for item in items
            if item.ticker is not None and item.ticker != ticker
        ]
        if mismatched:
            raise ResearchInputError(
                "Feed items must match the requested ticker or omit a ticker."
            )
        return items

    def _resolve_baseline(
        self,
        request: ResearchRunRequest,
    ) -> ResearchRun | None:
        if request.baseline_run_id is not None:
            baseline = self._store.get_run(request.baseline_run_id)
            if baseline.status != "completed" or baseline.cro_report is None:
                raise ResearchRunConflictError(
                    "A comparison baseline must have a completed CRO forecast."
                )
            if baseline.ticker != request.ticker:
                raise ResearchInputError(
                    "A baseline run must use the same ticker as the new run."
                )
            return baseline
        return self._store.latest_completed_run(request.ticker)

    @staticmethod
    def _agent_states(
        run: ResearchRun,
        name: AgentName,
        *,
        status: AgentStatus,
        metadata: LLMMetadata | None = None,
    ) -> dict[AgentName, AgentRunState]:
        states = dict(run.agent_states)
        states[name] = AgentRunState(
            status=status,
            metadata=metadata,
        )
        return states

    def _get_provider(self) -> LLMProvider:
        if self._provider is None:
            if self._provider_factory is None:
                raise RuntimeError("The configured LLM provider is unavailable.")
            self._provider = self._provider_factory()
        return self._provider

    def _get_evidence_verification(
        self,
        provider: LLMProvider,
    ) -> EvidenceVerificationService:
        if self._evidence_verification is None:
            self._evidence_verification = EvidenceVerificationService(
                self._evidence_ledger,
                VerificationAgent(provider),
            )
        return self._evidence_verification

    def _update(self, run: ResearchRun, **changes: object) -> ResearchRun:
        payload: dict[str, object] = run.model_dump(mode="python")
        payload.update(changes)
        payload["updated_at"] = datetime.now(timezone.utc)
        updated = ResearchRun.model_validate(payload)
        return self._store.update_run(updated)

    @staticmethod
    def _add_pipeline_limitations(
        report: CROReport,
        dispositions: list[FeedDisposition],
        market_source: str,
    ) -> CROReport:
        limitations = list(report.limitations)
        limitations.append(
            f"Market prices were sourced from {market_source} and are not "
            "independently audited or guaranteed to be live."
        )
        if dispositions:
            limitations.append(
                "Market Shock feed records are user-submitted. A verifier may "
                "assess what a passage says, but source authenticity and the "
                "truth of the underlying event are not independently established."
            )
        if any(
            item.disposition == "excluded_unverified_allegation"
            for item in dispositions
        ):
            limitations.append(
                "Unverified allegations were excluded from research-agent and "
                "verifier inputs."
            )
        if any(
            item.disposition == "isolated_prompt_injection"
            for item in dispositions
        ):
            limitations.append(
                "Prompt-injection-flagged documents were isolated and never sent "
                "to any LLM agent."
            )
        payload = report.model_dump(mode="python")
        payload["limitations"] = list(dict.fromkeys(limitations))
        return CROReport.model_validate(payload)

    @staticmethod
    def _forecast_comparison(
        baseline_run_id: str | None,
        previous: CROForecast | None,
        current_report: CROReport,
    ) -> ForecastComparison | None:
        if baseline_run_id is None or previous is None:
            return None

        current = current_report.forecast
        probability_change = (
            round((current.probability - previous.probability) * 100, 2)
            if current.probability is not None and previous.probability is not None
            else None
        )
        explanation: list[str] = []
        if previous.expected_direction == current.expected_direction:
            explanation.append(
                f"Expected direction remained {current.expected_direction}."
            )
        else:
            explanation.append(
                "Expected direction changed from "
                f"{previous.expected_direction} to {current.expected_direction}."
            )
        if probability_change is None:
            explanation.append(
                "A probability change is unavailable because at least one forecast "
                "did not provide a directional estimate."
            )
        else:
            explanation.append(
                "The subjective, uncalibrated probability changed by "
                f"{probability_change:+.2f} percentage points."
            )
        if previous.confidence_label != current.confidence_label:
            explanation.append(
                "Research confidence changed from "
                f"{previous.confidence_label} to {current.confidence_label}."
            )
        else:
            explanation.append(
                f"Research confidence remained {current.confidence_label}."
            )

        previous_support = {
            statement.text for statement in previous.supporting_factors
        }
        current_support = {
            statement.text for statement in current.supporting_factors
        }
        added = sorted(current_support - previous_support)
        removed = sorted(previous_support - current_support)
        if added:
            explanation.append(
                "New supporting factors: " + " | ".join(added[:3])
            )
        if removed:
            explanation.append(
                "Supporting factors no longer listed: " + " | ".join(removed[:3])
            )
        if not added and not removed:
            explanation.append("No supporting-factor text changed.")
        return ForecastComparison(
            previous_run_id=baseline_run_id,
            previous_direction=previous.expected_direction,
            current_direction=current.expected_direction,
            previous_probability=previous.probability,
            current_probability=current.probability,
            probability_change_percentage_points=probability_change,
            direction_changed=(
                previous.expected_direction != current.expected_direction
            ),
            confidence_changed=(
                previous.confidence_label != current.confidence_label
            ),
            explanation=explanation,
        )
