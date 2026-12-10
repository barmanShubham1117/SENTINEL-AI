import {
  Activity,
  ArrowDownRight,
  ArrowRight,
  Check,
  FileCheck2,
  GitCompareArrows,
  Scale,
  ShieldCheck,
} from "lucide-react";
import { HealthCheck } from "@/components/health-check";

const principles = [
  {
    number: "01",
    icon: FileCheck2,
    title: "Evidence, not assertion",
    description:
      "Keep material claims tied to sources, with verification and uncertainty visible.",
  },
  {
    number: "02",
    icon: Activity,
    title: "Numbers stay deterministic",
    description:
      "Market and risk calculations belong to transparent, testable code—not generated prose.",
  },
  {
    number: "03",
    icon: GitCompareArrows,
    title: "Challenge every thesis",
    description:
      "Consider the strongest counterargument before reaching a balanced conclusion.",
  },
];

const workflow = [
  "Company & macro context",
  "Evidence ledger",
  "Quantitative review",
  "Bull / bear synthesis",
];

export default function Home() {
  return (
    <main className="min-h-screen overflow-hidden bg-[#f7f7f2] text-[#17211d]">
      <header className="mx-auto flex w-full max-w-7xl items-center justify-between px-6 py-6 sm:px-10 lg:px-14">
        <a href="#" className="flex items-center gap-3" aria-label="Sentinel AI home">
          <span className="flex size-10 items-center justify-center rounded-xl bg-[#173b32] text-[#d9f27e]">
            <ShieldCheck aria-hidden="true" size={21} />
          </span>
          <span className="leading-tight">
            <span className="block text-sm font-bold tracking-[0.16em]">SENTINEL</span>
            <span className="block text-[10px] font-medium tracking-[0.3em] text-[#708079]">
              AI · EQUITY RESEARCH
            </span>
          </span>
        </a>
        <nav className="hidden items-center gap-9 text-sm text-[#52625b] md:flex">
          <a className="transition-colors hover:text-[#173b32]" href="#approach">
            Approach
          </a>
          <a className="transition-colors hover:text-[#173b32]" href="#principles">
            Principles
          </a>
          <a className="transition-colors hover:text-[#173b32]" href="#connection">
            System status
          </a>
        </nav>
        <a
          className="inline-flex items-center gap-2 rounded-full border border-[#d9ded6] px-4 py-2.5 text-xs font-semibold tracking-wide transition-colors hover:border-[#173b32] hover:bg-white"
          href="#connection"
        >
          API STATUS <ArrowDownRight aria-hidden="true" size={14} />
        </a>
      </header>

      <section className="mx-auto grid w-full max-w-7xl gap-14 px-6 pb-24 pt-16 sm:px-10 sm:pt-24 lg:grid-cols-[1.05fr_0.95fr] lg:items-center lg:gap-20 lg:px-14 lg:pb-32 lg:pt-24">
        <div className="relative z-10">
          <p className="mb-7 inline-flex items-center gap-2 rounded-full border border-[#dce4d6] bg-white/70 px-3.5 py-2 text-[10px] font-bold tracking-[0.18em] text-[#456253]">
            <span className="size-1.5 rounded-full bg-[#9bbf52]" />
            RESEARCH, WITH RECEIPTS.
          </p>
          <h1 className="max-w-2xl font-heading text-5xl leading-[1.08] tracking-[-0.045em] sm:text-6xl lg:text-[4.5rem]">
            Clarity for
            <br />
            India&apos;s public
            <br />
            <span className="text-[#66804a]">markets.</span>
          </h1>
          <p className="mt-7 max-w-xl text-base leading-7 text-[#64716b] sm:text-lg sm:leading-8">
            A disciplined research workbench built to separate verified facts,
            quantitative signals, and informed interpretation—before they become
            one investment thesis.
          </p>
          <div className="mt-9 flex flex-wrap items-center gap-4">
            <a
              className="inline-flex h-12 items-center gap-3 rounded-full bg-[#173b32] px-6 text-sm font-semibold text-white transition-colors hover:bg-[#245345]"
              href="#approach"
            >
              Explore the approach <ArrowRight aria-hidden="true" size={16} />
            </a>
            <span className="text-xs text-[#7b8780]">Built for considered decisions.</span>
          </div>
          <div className="mt-12 flex items-center gap-3 text-xs text-[#77837d]">
            <span className="flex size-7 items-center justify-center rounded-full border border-[#dce2da] text-[#66804a]">
              <Check aria-hidden="true" size={14} />
            </span>
            Evidence-first <span className="text-[#c3c9c1]">/</span> India-focused{" "}
            <span className="text-[#c3c9c1]">/</span> Research support
          </div>
        </div>

        <div className="relative">
          <div
            aria-hidden="true"
            className="absolute -right-20 -top-20 size-72 rounded-full bg-[#e8eddb] blur-3xl"
          />
          <div
            id="approach"
            className="relative rounded-[1.75rem] border border-[#e2e5dd] bg-white p-5 shadow-[0_24px_70px_-45px_rgba(27,51,40,0.38)] sm:p-8"
          >
            <div className="flex items-start justify-between gap-4 border-b border-[#edf0e9] pb-6">
              <div>
                <p className="text-[10px] font-bold tracking-[0.2em] text-[#8a958c]">
                  THE RESEARCH WORKBENCH
                </p>
                <h2 className="mt-2 font-heading text-2xl tracking-tight">
                  A clearer way to investigate.
                </h2>
              </div>
              <span className="rounded-full bg-[#f3f5ef] px-3 py-1.5 text-[10px] font-semibold text-[#65745f]">
                IN DEVELOPMENT
              </span>
            </div>

            <ol className="mt-5 space-y-2">
              {workflow.map((step, index) => (
                <li
                  className="flex items-center gap-4 rounded-xl bg-[#f8f9f6] px-4 py-3.5"
                  key={step}
                >
                  <span className="font-mono text-xs text-[#91a18c]">
                    0{index + 1}
                  </span>
                  <span className="flex-1 text-sm font-medium text-[#35433c]">
                    {step}
                  </span>
                  {index === workflow.length - 1 ? (
                    <Scale aria-hidden="true" className="text-[#71885c]" size={17} />
                  ) : (
                    <ArrowRight
                      aria-hidden="true"
                      className="text-[#bbc4b8]"
                      size={15}
                    />
                  )}
                </li>
              ))}
            </ol>

            <div id="connection" className="mt-6 scroll-mt-8">
              <HealthCheck />
            </div>
          </div>
          <div className="absolute -bottom-5 -left-4 hidden size-16 items-center justify-center rounded-2xl border border-[#e7e9e1] bg-white text-[#71885c] shadow-sm sm:flex">
            <FileCheck2 aria-hidden="true" size={24} />
          </div>
        </div>
      </section>

      <section
        id="principles"
        className="border-y border-[#e5e8e0] bg-white/60"
      >
        <div className="mx-auto w-full max-w-7xl px-6 py-20 sm:px-10 lg:px-14 lg:py-24">
          <div className="mb-12 max-w-xl">
            <p className="text-[10px] font-bold tracking-[0.2em] text-[#71885c]">
              BUILT AROUND TRUST
            </p>
            <h2 className="mt-4 font-heading text-3xl tracking-tight sm:text-4xl">
              Better questions.
              <br />
              More accountable answers.
            </h2>
          </div>
          <div className="grid gap-8 md:grid-cols-3 md:gap-10">
            {principles.map(({ number, icon: Icon, title, description }) => (
              <article className="border-t border-[#dfe4da] pt-5" key={number}>
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs text-[#9aa59a]">{number}</span>
                  <Icon aria-hidden="true" className="text-[#71885c]" size={19} />
                </div>
                <h3 className="mt-7 text-base font-semibold">{title}</h3>
                <p className="mt-2 max-w-sm text-sm leading-6 text-[#748078]">
                  {description}
                </p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <footer className="mx-auto flex w-full max-w-7xl flex-col gap-4 px-6 py-8 text-xs leading-5 text-[#849087] sm:px-10 md:flex-row md:items-center md:justify-between lg:px-14">
        <p>SENTINEL AI · An evidence-first Indian equity research workbench.</p>
        <p className="max-w-2xl md:text-right">
          For research support only. Not investment advice or a recommendation
          to buy or sell securities. Verify information with original sources.
        </p>
      </footer>
    </main>
  );
}
