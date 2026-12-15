import { useEffect, useState } from 'react'
import { deleteScenario, explain, listScenarios } from './api'
import type { Scenario } from './api'
import { CALCULATORS, formatValue } from './Calculator'

const MAX_COMPARE = 2

export default function Saved({ active }: { active: boolean }) {
  const [scenarios, setScenarios] = useState<Scenario[]>([])
  const [selected, setSelected] = useState<number[]>([])
  const [explanation, setExplanation] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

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

  const reload = () =>
    run(async () => {
      const loaded = await listScenarios()
      setScenarios(loaded)
      setSelected((current) => current.filter((id) => loaded.some((scenario) => scenario.id === id)))
    })

  // Refresh every time the tab is opened.
  useEffect(() => {
    if (active) {
      reload()
    }
  }, [active])

  function toggle(id: number) {
    setExplanation('')
    setSelected((current) => (current.includes(id) ? current.filter((item) => item !== id) : [...current, id]))
  }

  const remove = (id: number) =>
    run(async () => {
      await deleteScenario(id)
      setExplanation('')
      await reload()
    })

  const explainSelected = () =>
    run(async () => {
      const answer = await explain(selected)
      setExplanation(answer.text)
    })

  const chosen = scenarios.filter((scenario) => selected.includes(scenario.id))
  const sameType = new Set(chosen.map((scenario) => scenario.type)).size <= 1
  const canExplain = selected.length === 1
  const canCompare = selected.length === MAX_COMPARE && sameType

  return (
    <section className="saved">
      <div className="panel">
        {error && <p className="error" role="alert">{error}</p>}
        {scenarios.length === 0 && <p className="hint">No saved scenarios yet.</p>}
        <ul className="scenario-list">
          {scenarios.map((scenario) => (
            <li key={scenario.id} className="scenario">
              <label className="scenario-head">
                <input
                  type="checkbox"
                  checked={selected.includes(scenario.id)}
                  disabled={!selected.includes(scenario.id) && selected.length >= MAX_COMPARE}
                  onChange={() => toggle(scenario.id)}
                />
                <strong>{scenario.name}</strong>
                <span className="tag">{CALCULATORS[scenario.type].title}</span>
                <span className="hint">{scenario.created_at.slice(0, 10)}</span>
              </label>
              <dl className="summary compact">
                {CALCULATORS[scenario.type].summary.map((item) => (
                  <div key={item.key} className="summary-item">
                    <dt>{item.label}</dt>
                    <dd>{formatValue(scenario.results[item.key], item.unit)}</dd>
                  </div>
                ))}
              </dl>
              <button type="button" className="danger" onClick={() => remove(scenario.id)} disabled={busy}>
                Delete
              </button>
            </li>
          ))}
        </ul>

        <div className="actions">
          <button type="button" onClick={explainSelected} disabled={busy || !canExplain}>
            Explain
          </button>
          <button type="button" onClick={explainSelected} disabled={busy || !canCompare}>
            Compare
          </button>
        </div>
        {selected.length === MAX_COMPARE && !sameType && (
          <p className="hint">Compare needs two scenarios of the same type.</p>
        )}
        {explanation && <p className="explanation">{explanation}</p>}
      </div>
    </section>
  )
}
