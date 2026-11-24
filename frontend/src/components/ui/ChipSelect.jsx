import { Check } from 'lucide-react'

export default function ChipSelect({ options = [], selected = [], onChange, multiple = true, label }) {
  const toggle = (option) => {
    if (!multiple) {
      onChange([option])
      return
    }
    onChange(selected.includes(option) ? selected.filter((item) => item !== option) : [...selected, option])
  }

  return (
    <div className="flex flex-wrap gap-2" role="group" aria-label={label}>
      {options.map((option) => {
        const active = selected.includes(option)
        return (
          <button
            key={option}
            type="button"
            onClick={() => toggle(option)}
            aria-pressed={active}
            className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-2 text-sm font-medium transition ${
              active
                ? 'border-ink-500 bg-ink-600 text-white shadow-sm'
                : 'border-slate-200 bg-white text-slate-600 hover:border-ink-300 hover:bg-ink-50'
            }`}
          >
            {active && <Check size={14} />}
            {option}
          </button>
        )
      })}
    </div>
  )
}
