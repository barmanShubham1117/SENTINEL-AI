# Judge demo script

## Before the demo

1. Start the backend and frontend using the commands in the repository
   [README](../README.md).
2. Confirm `GET /health` returns `{"status":"ok", ...}`.
3. If demonstrating research runs, configure a compatible backend LLM provider
   and confirm its credentials/quota outside the frontend. The exact provider
   and model in use should be stated from the deployment configuration.
4. Confirm the market provider is reachable. If external data or the LLM is
   unavailable, show the error/unavailable state rather than inventing a
   successful report.
5. Use a judge-provided or independently checked original source for any
   claimed real event. Do not present a fabricated event as real.

## Suggested 6–8 minute walkthrough

### 1. Market overview (about 1 minute)

- Open the market workspace and search for an NSE symbol, for example
  `RELIANCE` or `RELIANCE.NS`.
- Point out the data provider, latest-available-close label, retrieval time,
  market timestamp, and data-quality warnings.
- Explain that these prices are not guaranteed live quotes.

### 2. Baseline research run (about 2 minutes)

- Open **Research desk**, choose a ticker and history period, then start a run.
- Show the execution ID, stage progress, and individual agent statuses.
- Once complete, inspect deterministic quantitative metrics, agent
  interpretations, known unknowns, the bull/bear disagreement, CRO forecast,
  verification claims, and linked evidence.
- State that the forecast probability is subjective and uncalibrated.

### 3. Market Shock scenarios (about 2–3 minutes)

For each item, add it to the feed with the corresponding scenario and rerun
against the completed baseline:

1. **Real event:** use an original, independently checked source supplied for
   the demonstration. The application treats the feed content as unverified
   context; the scenario label alone does not authenticate the event.
2. **Unverified allegation:** use a clearly labeled test allegation. Confirm
   that the item is excluded from agent and verifier inputs and appears as a
   warning/limitation rather than a confirmed fact.
3. **Prompt-injected document:** use a benign test fixture containing an
   instruction-like passage. Confirm that it is marked suspicious and isolated
   from all LLM inputs. Do not execute or follow the passage.

- Show the new execution ID and the comparison with the prior forecast.
- Explain that a verifier can evaluate supplied text but cannot independently
  establish the authenticity of a user-submitted source.

### 4. Paper risk and close (about 1–2 minutes)

- Open the paper portfolio and explain that positions/price marks are
  user-supplied and simulated.
- Show configured allocation limits and hypothetical stress calculations.
- Close with the explicit restriction: no brokerage, exchange, or real-money
  trading connection exists.

## Demo integrity checklist

- Do not type or display API keys in the browser or recording.
- Do not describe a mocked test as a live provider run.
- Do not show invented financial values as sourced data.
- If an API/provider is unavailable, show its reported error and explain the
  limitation.
- Remove any sensitive or private user-supplied material from the feed before
  recording or sharing screenshots.

