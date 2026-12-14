import { Bar, BarChart, CartesianGrid, ResponsiveContainer, XAxis, YAxis } from 'recharts'
import { Empty } from '../components/ui'

interface Point {
  label: string
  value: number
}

export default function MetricChart({
  title,
  points,
  percentage = false,
}: {
  title: string
  points: Point[]
  percentage?: boolean
}) {
  return (
    <figure className="card stack">
      <figcaption>
        <h2>{title}</h2>
      </figcaption>
      {points.length === 0 ? (
        <Empty text="No observations in this period." />
      ) : (
        <>
          <div className="analytics-chart" aria-hidden="true">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart accessibilityLayer={false} data={points} margin={{ top: 12, bottom: 4 }}>
                <CartesianGrid stroke="var(--line)" vertical={false} />
                <XAxis dataKey="label" tick={{ fill: 'var(--muted)', fontSize: 11 }} minTickGap={18} />
                <YAxis
                  domain={percentage ? [0, 100] : [0, 'auto']}
                  allowDecimals={percentage}
                  tick={{ fill: 'var(--muted)', fontSize: 11 }}
                  width={42}
                />
                <Bar dataKey="value" fill="var(--accent)" radius={[4, 4, 0, 0]} isAnimationActive={false} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <details>
            <summary>View chart data</summary>
            <ul className="stack">
              {points.map((point) => (
                <li key={point.label} className="spread">
                  <span>{point.label}</span>
                  <strong>
                    {point.value.toLocaleString()}
                    {percentage ? '%' : ''}
                  </strong>
                </li>
              ))}
            </ul>
          </details>
        </>
      )}
    </figure>
  )
}
