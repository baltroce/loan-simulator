import { useEffect, useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { calculate, explain, saveScenario } from './api'
import type { CalcResult, Payload, ScenarioType } from './api'

const DEBOUNCE_MS = 300

export interface FieldConfig {
  key: string
  label: string
  min: number
  max: number
  step: number
  integer?: boolean
}

export interface SummaryConfig {
  key: string
  label: string
  unit: 'money' | 'months'
}

export interface SeriesConfig {
  key: string
  label: string
  color: string
}

export interface CalculatorConfig {
  type: ScenarioType
  title: string
  fields: FieldConfig[]
  defaults: Record<string, number>
  summary: SummaryConfig[]
  series: SeriesConfig[]
}

// One component serves both calculators: only this config differs.
export const CALCULATORS: Record<ScenarioType, CalculatorConfig> = {
  loan: {
    type: 'loan',
    title: 'Loan',
    fields: [
      { key: 'principal', label: 'Loan amount (EUR)', min: 0, max: 10_000_000, step: 1000 },
      { key: 'annual_rate_pct', label: 'Interest rate (% per year)', min: 0, max: 30, step: 0.1 },
      { key: 'years', label: 'Term (years)', min: 1, max: 40, step: 1, integer: true },
      { key: 'extra_monthly', label: 'Extra payment per month (EUR)', min: 0, max: 100_000, step: 50 },
    ],
    defaults: { principal: 200_000, annual_rate_pct: 4, years: 30, extra_monthly: 0 },
    summary: [
      { key: 'payment', label: 'Monthly payment', unit: 'money' },
      { key: 'total_interest', label: 'Total interest', unit: 'money' },
      { key: 'total_paid', label: 'Total paid', unit: 'money' },
      { key: 'payoff_months', label: 'Payoff time', unit: 'months' },
      { key: 'interest_saved', label: 'Interest saved by extra payments', unit: 'money' },
    ],
    series: [
      { key: 'balance', label: 'Remaining balance', color: 'var(--series-1)' },
      { key: 'interest', label: 'Interest paid in year', color: 'var(--series-2)' },
      { key: 'principal', label: 'Principal paid in year', color: 'var(--series-3)' },
    ],
  },
  savings: {
    type: 'savings',
    title: 'Savings',
    fields: [
      { key: 'initial', label: 'Starting amount (EUR)', min: 0, max: 10_000_000, step: 1000 },
      { key: 'monthly_contribution', label: 'Contribution per month (EUR)', min: 0, max: 100_000, step: 50 },
      { key: 'annual_rate_pct', label: 'Interest rate (% per year)', min: 0, max: 30, step: 0.1 },
      { key: 'years', label: 'Duration (years)', min: 1, max: 40, step: 1, integer: true },
      { key: 'inflation_pct', label: 'Inflation (% per year)', min: 0, max: 20, step: 0.1 },
    ],
    defaults: { initial: 1000, monthly_contribution: 200, annual_rate_pct: 3, years: 20, inflation_pct: 2 },
    summary: [
      { key: 'final_balance', label: 'Final balance', unit: 'money' },
      { key: 'total_contributed', label: 'Total contributed', unit: 'money' },
      { key: 'interest_earned', label: 'Interest earned', unit: 'money' },
      { key: 'real_final_balance', label: 'Final balance in today\'s money', unit: 'money' },
    ],
    series: [
      { key: 'balance', label: 'Balance', color: 'var(--series-1)' },
      { key: 'real_balance', label: 'Balance in today\'s money', color: 'var(--series-2)' },
      { key: 'contributed', label: 'Contributed', color: 'var(--series-3)' },
    ],
  },
}

// Formats API strings without converting them to numbers.
export function formatValue(value: unknown, unit: SummaryConfig['unit']): string {
  const text = String(value)
  if (unit === 'months') {
    return `${text} months`
  }
  const [whole, cents = '00'] = text.split('.')
  return `${whole.replace(/\B(?=(\d{3})+(?!\d))/g, ',')}.${cents} €`
}

function toPayload(config: CalculatorConfig, values: Record<string, number>): Payload {
  return Object.fromEntries(
    config.fields.map((field) => [field.key, field.integer ? values[field.key] : String(values[field.key])]),
  )
}

function toChartRows(config: CalculatorConfig, result: CalcResult) {
  return result.yearly.map((row) => ({
    year: row.year,
    ...Object.fromEntries(config.series.map((series) => [series.key, Number(row[series.key])])),
  }))
}

export default function Calculator({ config }: { config: CalculatorConfig }) {
  const [values, setValues] = useState(config.defaults)
  const [result, setResult] = useState<CalcResult | null>(null)
  const [name, setName] = useState('')
  const [savedId, setSavedId] = useState<number | null>(null)
  const [explanation, setExplanation] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let stale = false
    const timer = setTimeout(() => {
      calculate(config.type, toPayload(config, values))
        .then((data) => {
          if (!stale) {
            setResult(data)
            setError('')
          }
        })
        .catch((problem: Error) => {
          if (!stale) {
            setError(problem.message)
          }
        })
    }, DEBOUNCE_MS)
    return () => {
      stale = true
      clearTimeout(timer)
    }
  }, [config, values])

  function changeValue(key: string, value: number) {
    setValues({ ...values, [key]: value })
    setSavedId(null)
    setExplanation('')
  }

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    try {
      await action()
    } catch (problem) {
      setError((problem as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const save = () =>
    run(async () => {
      const saved = await saveScenario(config.type, name.trim() || config.title, toPayload(config, values))
      setSavedId(saved.id)
    })

  const explainSaved = () =>
    run(async () => {
      const answer = await explain([savedId as number])
      setExplanation(answer.text)
    })

  return (
    <section className="calculator">
      <form className="panel inputs" onSubmit={(event) => event.preventDefault()}>
        {config.fields.map((field) => (
          <label key={field.key} className="field">
            <span className="field-label">
              {field.label}
              <strong>{values[field.key]}</strong>
            </span>
            <input
              type="range"
              min={field.min}
              max={field.max}
              step={field.step}
              value={values[field.key]}
              onChange={(event) => changeValue(field.key, Number(event.target.value))}
            />
          </label>
        ))}
      </form>

      <div className="panel results">
        {error && <p className="error" role="alert">{error}</p>}
        {result && (
          <dl className="summary">
            {config.summary.map((item) => (
              <div key={item.key} className="summary-item">
                <dt>{item.label}</dt>
                <dd>{formatValue(result[item.key], item.unit)}</dd>
              </div>
            ))}
          </dl>
        )}
        {result && (
          <div className="chart">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={toChartRows(config, result)}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="year" />
                <YAxis width={80} />
                <Tooltip />
                <Legend />
                {config.series.map((series) => (
                  <Line
                    key={series.key}
                    type="monotone"
                    dataKey={series.key}
                    name={series.label}
                    stroke={series.color}
                    dot={false}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}

        <div className="actions">
          <input
            type="text"
            maxLength={100}
            placeholder={`Name (default: ${config.title})`}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
          <button type="button" onClick={save} disabled={busy || !result}>
            Save
          </button>
          <button type="button" onClick={explainSaved} disabled={busy || savedId === null}>
            Explain
          </button>
        </div>
        {savedId !== null && <p className="hint">Saved. You can now explain it, or compare it on the Saved tab.</p>}
        {explanation && <p className="explanation">{explanation}</p>}
      </div>
    </section>
  )
}
