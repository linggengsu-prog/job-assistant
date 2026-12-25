import { useEffect, useRef } from 'react'
import * as echarts from 'echarts'

interface ScoreRadarProps {
  salary: number | null
  growth: number | null
  match: number | null
  stability: number | null
  wlb: number | null
  theme: 'dark' | 'light'
}

export function ScoreRadarChart({
  salary,
  growth,
  match,
  stability,
  wlb,
  theme,
}: ScoreRadarProps) {
  const containerRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    const el = containerRef.current
    if (!el) return
    const chart = echarts.init(el)
    const isDark = theme === 'dark'

    const toPct = (v: number | null, max: number) =>
      v === null ? 0 : Math.max(0, Math.min(100, Math.round((v / max) * 100)))

    const indicator = [
      { name: `薪资待遇\n${salary === null ? '未知' : `${salary}/25`}`, max: 100 },
      { name: `职业发展\n${growth === null ? '未知' : `${growth}/25`}`, max: 100 },
      { name: `岗位匹配\n${match === null ? '未知' : `${match}/20`}`, max: 100 },
      { name: `工作稳定\n${stability === null ? '未知' : `${stability}/15`}`, max: 100 },
      { name: `生活平衡\n${wlb === null ? '未知' : `${wlb}/15`}`, max: 100 },
    ]

    chart.setOption({
      backgroundColor: 'transparent',
      radar: {
        indicator,
        radius: '64%',
        splitNumber: 4,
        axisName: {
          color: isDark ? '#98a6b8' : '#475569',
          fontSize: 12,
          lineHeight: 16,
        },
        splitLine: {
          lineStyle: { color: isDark ? '#1f2a38' : '#dde3ea' },
        },
        splitArea: {
          areaStyle: {
            color: isDark
              ? ['rgba(255,255,255,0.015)', 'rgba(255,255,255,0.03)']
              : ['rgba(15,23,42,0.02)', 'rgba(15,23,42,0.045)'],
          },
        },
        axisLine: {
          lineStyle: { color: isDark ? '#2d3c50' : '#cbd5e1' },
        },
      },
      tooltip: {
        trigger: 'item',
        backgroundColor: isDark ? '#111822' : '#ffffff',
        borderColor: isDark ? '#2d3c50' : '#cbd5e1',
        textStyle: { color: isDark ? '#eef2f7' : '#0f172a', fontSize: 12 },
      },
      series: [
        {
          type: 'radar',
          data: [
            {
              name: '维度得分率 (%)',
              value: [
                toPct(salary, 25),
                toPct(growth, 25),
                toPct(match, 20),
                toPct(stability, 15),
                toPct(wlb, 15),
              ],
              symbolSize: 6,
              itemStyle: { color: isDark ? '#10b981' : '#059669' },
              lineStyle: { width: 2, color: isDark ? '#10b981' : '#059669' },
              areaStyle: {
                color: isDark
                  ? 'rgba(16, 185, 129, 0.22)'
                  : 'rgba(5, 150, 105, 0.16)',
              },
            },
          ],
        },
      ],
    })

    const onResize = () => chart.resize()
    window.addEventListener('resize', onResize)
    return () => {
      window.removeEventListener('resize', onResize)
      chart.dispose()
    }
  }, [salary, growth, match, stability, wlb, theme])

  return <div ref={containerRef} className="w-full h-64" />
}
