export const STEPS = ['Postcode and products', 'Delivery window', 'Fit and add-ons', 'Pay', 'Confirmation'] as const;

/** Five-step shopper indicator; `current` is 1-based. Collapses to a summary below 576px. */
export function StepIndicator({ current }: { current: 1 | 2 | 3 | 4 | 5 }) {
  return (
    <nav className="stepper" aria-label="Order steps">
      <p className="step-compact m-0 font-semibold">
        Step {current} of {STEPS.length}: {STEPS[current - 1]}
      </p>
      <ol className="steps">
        {STEPS.map((label, i) => (
          <li key={label} className={i + 1 === current ? 'cur' : undefined} aria-current={i + 1 === current ? 'step' : undefined}>
            <span className="num">{i + 1}</span>
            {label}
          </li>
        ))}
      </ol>
    </nav>
  );
}
