'use client';

import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { History } from '../lib/contracts';
import { monthlySeries } from '../lib/ndvi';

export default function NdviChart({ history }: { history: History }) {
  return <div className="chart" aria-label={`Courbe NDVI mensuelle pour ${history.year}`}>
    <ResponsiveContainer width="100%" height="100%" minWidth={0} initialDimension={{ width: 640, height: 270 }}>
      <LineChart data={monthlySeries(history)} margin={{ top: 8, right: 18, left: 4, bottom: 5 }}>
        <CartesianGrid vertical={false} stroke="#dfe8df" />
        <XAxis dataKey="label" tickLine={false} axisLine={false} minTickGap={6} tick={{ fontSize: 11, fill: '#53635a' }} />
        <YAxis domain={[-1, 1]} ticks={[-1, -0.5, 0, 0.5, 1]} width={34}
          tickLine={false} axisLine={false} tick={{ fontSize: 11, fill: '#53635a' }} />
        <Tooltip />
        <Line type="linear" dataKey="ndvi" name="NDVI" stroke="#21744f" strokeWidth={3}
          dot={{ r: 3, fill: '#21744f' }} connectNulls={false} isAnimationActive={false} />
      </LineChart>
    </ResponsiveContainer>
  </div>;
}
