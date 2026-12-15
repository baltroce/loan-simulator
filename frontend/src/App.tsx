import { useState } from 'react'
import Calculator, { CALCULATORS } from './Calculator'
import Saved from './Saved'

type Tab = 'loan' | 'savings' | 'saved'

const TABS: { id: Tab; label: string }[] = [
  { id: 'loan', label: 'Loan' },
  { id: 'savings', label: 'Savings' },
  { id: 'saved', label: 'Saved' },
]

export default function App() {
  const [tab, setTab] = useState<Tab>('loan')

  return (
    <div className="app">
      <header>
        <h1>Loan &amp; Savings Simulator</h1>
        <nav className="tabs" role="tablist">
          {TABS.map((item) => (
            <button
              key={item.id}
              type="button"
              role="tab"
              aria-selected={tab === item.id}
              className={tab === item.id ? 'tab active' : 'tab'}
              onClick={() => setTab(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>
      </header>

      {/* All tabs stay mounted (hidden) so slider values are kept when switching. */}
      <main>
        <div hidden={tab !== 'loan'}>
          <Calculator config={CALCULATORS.loan} />
        </div>
        <div hidden={tab !== 'savings'}>
          <Calculator config={CALCULATORS.savings} />
        </div>
        <div hidden={tab !== 'saved'}>
          <Saved active={tab === 'saved'} />
        </div>
      </main>

      <footer>Educational only, not financial advice.</footer>
    </div>
  )
}
