import { Check, CircleDashed, Hand, Loader2, MinusCircle } from 'lucide-react'
import type { ScanReport } from '../api'

/**
 * The four stages, always visible, with the human gate made explicit.
 *
 * This is the answer to the event's own question -- "where should humans stay in the
 * loop?" -- rendered rather than claimed. FolderGate decides what to read, what to
 * execute, and how to interpret the trace autonomously, then *stops*. Step four does
 * not start until a person presses the button, and no model is in that path.
 *
 * Status is derived from the report, never tracked separately: a stage cannot claim to
 * have run when the data says otherwise.
 */

type StepState = 'idle' | 'running' | 'done' | 'skipped' | 'awaiting'

const STATE_STYLE: Record<StepState, string> = {
  idle: 'text-sage/40',
  running: 'text-warn',
  done: 'text-ink',
  skipped: 'text-sage/60',
  awaiting: 'text-warn',
}

function StepIcon({ state }: { state: StepState }) {
  if (state === 'running') return <Loader2 size={14} className="animate-spin text-warn" />
  if (state === 'done') return <Check size={14} className="text-safe" />
  if (state === 'skipped') return <MinusCircle size={14} className="text-sage/50" />
  if (state === 'awaiting') return <Hand size={14} className="text-warn" />
  return <CircleDashed size={14} className="text-taupe" />
}

interface Step {
  n: string
  label: string
  detail: string
  state: StepState
  autonomous: boolean
}

function buildSteps(
  report: ScanReport | null,
  status: 'idle' | 'scanning' | 'result' | 'defanging',
): Step[] {
  const scanning = status === 'scanning'
  const defanging = status === 'defanging'
  const has = report !== null
  const findings = report?.findings?.length ?? 0
  const quarantined = report?.verdict === 'quarantined'
  const defanged = Boolean(report?.defanged?.output_path)
  const emulation = report?.emulation
  // Every collection in the generated schema is optional, so read them defensively --
  // a pipeline that throws would take down the page it is meant to be narrating.
  const triggerCount = emulation?.triggers_extracted?.length ?? 0
  const removedCount = report?.defanged?.files_removed?.length ?? 0
  const modifiedCount = report?.defanged?.files_modified?.length ?? 0
  const fileCount = new Set(report?.findings?.map((f) => f.file) ?? []).size

  // Emulation is the first thing we cut, so "unavailable" is a first-class outcome
  // rather than an error -- the pipeline has to say so plainly.
  const emulationState: StepState = !has
    ? 'idle'
    : emulation?.ran
      ? 'done'
      : emulation
        ? 'skipped'
        : 'running'

  return [
    {
      n: '01',
      label: 'Static scan',
      detail: scanning
        ? 'enumerating agent config across four tool ecosystems'
        : has
          ? `${findings} finding${findings === 1 ? '' : 's'} across ${fileCount} file${
              fileCount === 1 ? '' : 's'
            }`
          : 'rules files, MCP config, task runners, planted binaries',
      state: scanning ? 'running' : has ? 'done' : 'idle',
      autonomous: true,
    },
    {
      n: '02',
      label: 'Chain analysis',
      detail: has
        ? quarantined
          ? 'findings joined into one attack path'
          : 'nothing to correlate'
        : 'how the findings combine, not four separate flags',
      state: scanning ? 'idle' : has ? 'done' : 'idle',
      autonomous: true,
    },
    {
      n: '03',
      label: 'Trigger emulation',
      detail:
        emulationState === 'done'
          ? `${triggerCount} trigger${triggerCount === 1 ? '' : 's'} run in a sandbox, egress denied`
          : emulationState === 'skipped'
            ? emulation?.reason || 'sandbox unavailable — static result stands alone'
            : 'run only what the IDE would run, with no network',
      state: emulationState,
      autonomous: true,
    },
    {
      n: '04',
      label: 'Defang',
      detail: defanging
        ? 'writing a neutralised copy'
        : defanged
          ? `clean copy written — ${removedCount} removed, ${modifiedCount} rewritten`
          : quarantined
            ? 'your decision — nothing is modified until you say so'
            : 'deterministic, no model in the destructive path',
      state: defanging
        ? 'running'
        : defanged
          ? 'done'
          : quarantined
            ? 'awaiting'
            : 'idle',
      autonomous: false,
    },
  ]
}

export default function Pipeline({
  report,
  status,
}: {
  report: ScanReport | null
  status: 'idle' | 'scanning' | 'result' | 'defanging'
}) {
  const steps = buildSteps(report, status)

  return (
    <section
      aria-label="Analysis pipeline"
      className="rounded-2xl border border-rule bg-card px-6 py-5 sm:px-7"
    >
      <div className="flex items-baseline justify-between gap-4 border-b border-rule pb-3">
        <span className="label-caps">Pipeline</span>
        <span className="text-[11px] text-sage">
          steps 01–03 run autonomously · 04 is yours
        </span>
      </div>

      <ol className="mt-4 space-y-0">
        {steps.map((step, i) => (
          <li key={step.n} className="relative flex gap-4 pb-4 last:pb-0">
            {/* The spine, joining the steps into one sequence. */}
            {i < steps.length - 1 && (
              <span aria-hidden className="absolute top-6 bottom-0 left-[7px] w-px bg-rule" />
            )}

            <span className="relative z-10 mt-1 flex size-4 shrink-0 items-center justify-center rounded-full bg-card">
              <StepIcon state={step.state} />
            </span>

            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-baseline gap-x-2.5">
                <span className="font-mono text-[11px] text-taupe">{step.n}</span>
                <span className={`text-sm font-medium ${STATE_STYLE[step.state]}`}>
                  {step.label}
                </span>
                {step.state === 'awaiting' && (
                  <span className="rounded-full bg-warn/15 px-2 py-0.5 text-[10px] font-semibold tracking-wider text-warn uppercase">
                    Your call
                  </span>
                )}
                {step.state === 'skipped' && (
                  <span className="text-[10px] tracking-wider text-sage/60 uppercase">
                    unavailable
                  </span>
                )}
              </div>
              <p className="mt-0.5 text-xs leading-relaxed text-sage">{step.detail}</p>
            </div>
          </li>
        ))}
      </ol>
    </section>
  )
}
