import { useEffect, useRef } from 'react'
import * as echarts from 'echarts'
import type { FunnelStageItem, QuadrantPoint } from '../api/client'

interface FunnelProps {
  data: FunnelStageItem[]
  theme: 'dark' | 'light'
}

export function ScreeningFunnelChart({ data, theme }: FunnelProps) {
  const ref = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    const el = ref.current
    if (!el || data.length === 0) return
    const chart = echarts.init(el)
    const isDark = theme === 'dark'
    const base = data[0]?.count || 1

    const colors = isDark
      ? ['#3b82f6', '#0ea5e9', '#6366f1', '#f59e0b', '#10b981']
      : ['#2563eb', '#0284c7', '#4f46e5', '#d97706', '#059669']

    chart.setOption({
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'item',
        backgroundColor: isDark ? '#111822' : '#ffffff',
        borderColor: isDark ? '#2d3c50' : '#cbd5e1',
        textStyle: { color: isDark ? '#eef2f7' : '#0f172a', fontSize: 12 },
        formatter: (params: { name: string; value: number }) => {
          const pct = Math.round((params.value / base) * 100)
          return `<div style="font-weight:600;margin-bottom:2px">${params.name}</div><div>数量：<b>${params.value}</b> 岗（占总库 ${pct}%）</div>`
        },
      },
      series: [
        {
          name: '排雷转化漏斗',
          type: 'funnel',
          left: '6%',
          right: '6%',
          top: 10,
          bottom: 10,
          minSize: '28%',
          maxSize: '96%',
          sort: 'descending',
          gap: 4,
          label: {
            show: true,
            position: 'inside',
            color: '#f8fafc',
            fontSize: 11,
            fontWeight: 600,
            formatter: '{b}：{c}',
          },
          itemStyle: {
            borderColor: isDark ? '#0b1118' : '#ffffff',
            borderWidth: 1,
            borderRadius: 3,
          },
          data: data.map((item, idx) => ({
            name: item.stage,
            value: item.count,
            itemStyle: { color: colors[idx % colors.length] },
          })),
        },
      ],
    })

    const onResize = () => chart.resize()
    window.addEventListener('resize', onResize)
    return () => {
      window.removeEventListener('resize', onResize)
      chart.dispose()
    }
  }, [data, theme])

  return <div ref={ref} className="w-full h-56" />
}

interface QuadrantProps {
  points: QuadrantPoint[]
  salaryMin?: number
  salaryMax?: number
  theme: 'dark' | 'light'
  onSelectJob: (jobId: number) => void
}

const LIGHT_COLOR: Record<string, string> = {
  green: '#10b981',
  yellow: '#f59e0b',
  red: '#f43f5e',
  none: '#64748b',
}

const LIGHT_TEXT: Record<string, string> = {
  green: '绿灯安全',
  yellow: '黄灯待核实',
  red: '红灯预警',
  none: '未背调',
}

export function SalaryMatchQuadrantChart({
  points,
  salaryMax = 12000,
  theme,
  onSelectJob,
}: QuadrantProps) {
  const ref = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    const valid = points.filter((p) => typeof p.salary_mid_k === 'number' && p.salary_mid_k !== null)
    const chart = echarts.init(el)
    const isDark = theme === 'dark'
    const targetK = Math.max(8, Math.round(salaryMax / 1000))

    const groupData = (light: 'green' | 'yellow' | 'red' | 'none') =>
      valid
        .filter((p) => p.verdict_light === light)
        .map((p) => ({
          name: p.company_name,
          value: [p.salary_mid_k as number, p.total_score],
          jobData: p,
          symbolSize: p.has_full_jd ? 22 : 16,
        }))

    const maxX = Math.max(26, ...valid.map((p) => (p.salary_mid_k ?? 0) + 3))

    chart.setOption({
      backgroundColor: 'transparent',
      grid: { left: 48, right: 24, top: 36, bottom: 44 },
      legend: {
        top: 0,
        right: 0,
        itemWidth: 10,
        itemHeight: 10,
        textStyle: { color: isDark ? '#98a6b8' : '#475569', fontSize: 11 },
      },
      tooltip: {
        trigger: 'item',
        backgroundColor: isDark ? '#111822' : '#ffffff',
        borderColor: isDark ? '#2d3c50' : '#cbd5e1',
        textStyle: { color: isDark ? '#eef2f7' : '#0f172a', fontSize: 12 },
        formatter: (params: { data?: { jobData?: QuadrantPoint } }) => {
          const p = params.data?.jobData
          if (!p) return ''
          const lightLabel = LIGHT_TEXT[p.verdict_light] ?? '未知'
          const lightCol = LIGHT_COLOR[p.verdict_light] ?? '#64748b'
          return [
            `<div style="font-weight:700;margin-bottom:4px">${p.company_name} · ${p.title}</div>`,
            `<div>薪资：<b>${p.salary_raw || '面议'}</b>（中位 ${p.salary_mid_k}K）</div>`,
            `<div>综合评分：<b>${p.total_score.toFixed(1)}</b> 分（${p.recommend_level}）</div>`,
            `<div>背调评级：<span style="color:${lightCol};font-weight:600">${lightLabel}</span> · ${p.has_full_jd ? '完整 JD' : '摘要背调'}</div>`,
            `<div style="margin-top:4px;font-size:11px;opacity:0.72">点击气泡直开 4-Tab 情报档案 →</div>`,
          ].join('')
        },
      },
      xAxis: {
        name: '月薪中位数 (K)',
        nameLocation: 'middle',
        nameGap: 26,
        min: 5,
        max: maxX,
        nameTextStyle: { color: isDark ? '#98a6b8' : '#475569', fontSize: 11 },
        axisLabel: {
          color: isDark ? '#98a6b8' : '#475569',
          fontSize: 11,
          formatter: '{value}K',
        },
        splitLine: { lineStyle: { color: isDark ? '#1a2432' : '#e2e8f0', type: 'dashed' } },
      },
      yAxis: {
        name: '匹配分',
        min: 55,
        max: 96,
        nameTextStyle: { color: isDark ? '#98a6b8' : '#475569', fontSize: 11 },
        axisLabel: { color: isDark ? '#98a6b8' : '#475569', fontSize: 11 },
        splitLine: { lineStyle: { color: isDark ? '#1a2432' : '#e2e8f0', type: 'dashed' } },
      },
      series: (['green', 'yellow', 'red', 'none'] as const)
        .filter((l) => valid.some((p) => p.verdict_light === l))
        .map((light, idx) => ({
          name: LIGHT_TEXT[light],
          type: 'scatter' as const,
          data: groupData(light),
          cursor: 'pointer',
          itemStyle: {
            color: LIGHT_COLOR[light],
            opacity: 0.88,
            borderColor: isDark ? '#0b1118' : '#ffffff',
            borderWidth: 1.5,
          },
          label: {
            show: true,
            position: 'top',
            formatter: (params: { data?: { jobData?: QuadrantPoint } }) =>
              params.data?.jobData?.company_name.slice(0, 6) ?? '',
            fontSize: 10,
            color: isDark ? '#cbd5e1' : '#334155',
          },
          markLine:
            idx === 0
              ? {
                  silent: true,
                  symbol: 'none',
                  lineStyle: {
                    color: isDark ? 'rgba(16,185,129,0.45)' : 'rgba(5,150,105,0.45)',
                    type: 'dashed',
                    width: 1,
                  },
                  label: {
                    color: isDark ? '#98a6b8' : '#475569',
                    fontSize: 10,
                  },
                  data: [
                    { yAxis: 80, name: '80分推荐线', label: { formatter: '80分 强烈推荐' } },
                    { xAxis: targetK, name: '期望上限', label: { formatter: `期望 ${targetK}K` } },
                  ],
                }
              : undefined,
        })),
    })

    chart.on('click', (params: unknown) => {
      const p = (params as { data?: { jobData?: QuadrantPoint } })?.data?.jobData
      if (p?.job_id) onSelectJob(p.job_id)
    })

    const onResize = () => chart.resize()
    window.addEventListener('resize', onResize)
    return () => {
      window.removeEventListener('resize', onResize)
      chart.dispose()
    }
  }, [points, salaryMax, theme, onSelectJob])

  return <div ref={ref} className="w-full h-80" />
}

interface DistrictProps {
  data: Array<{ name: string; count: number }>
  theme: 'dark' | 'light'
}

export function DistrictDistributionChart({ data, theme }: DistrictProps) {
  const ref = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    const el = ref.current
    if (!el || data.length === 0) return
    const chart = echarts.init(el)
    const isDark = theme === 'dark'
    const reversed = [...data].reverse()

    chart.setOption({
      backgroundColor: 'transparent',
      grid: { left: 56, right: 26, top: 8, bottom: 20 },
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        backgroundColor: isDark ? '#111822' : '#ffffff',
        borderColor: isDark ? '#2d3c50' : '#cbd5e1',
        textStyle: { color: isDark ? '#eef2f7' : '#0f172a', fontSize: 12 },
      },
      xAxis: {
        type: 'value',
        minInterval: 1,
        axisLabel: { color: isDark ? '#98a6b8' : '#475569', fontSize: 10 },
        splitLine: { lineStyle: { color: isDark ? '#1a2432' : '#e2e8f0' } },
      },
      yAxis: {
        type: 'category',
        data: reversed.map((d) => d.name),
        axisLabel: { color: isDark ? '#cbd5e1' : '#334155', fontSize: 11 },
        axisLine: { lineStyle: { color: isDark ? '#2d3c50' : '#cbd5e1' } },
      },
      series: [
        {
          type: 'bar',
          data: reversed.map((d) => d.count),
          barWidth: 14,
          itemStyle: {
            color: isDark ? '#10b981' : '#059669',
            borderRadius: [0, 4, 4, 0],
          },
          label: {
            show: true,
            position: 'right',
            color: isDark ? '#eef2f7' : '#0f172a',
            fontSize: 11,
            fontWeight: 600,
          },
        },
      ],
    })

    const onResize = () => chart.resize()
    window.addEventListener('resize', onResize)
    return () => {
      window.removeEventListener('resize', onResize)
      chart.dispose()
    }
  }, [data, theme])

  return <div ref={ref} className="w-full h-40" />
}
