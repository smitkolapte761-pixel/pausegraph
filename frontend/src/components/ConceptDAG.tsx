import React, { useMemo } from 'react'
import type { CausalEdge, ConceptNode, EdgeAlignment, NodeAlignment, NodeStatus } from '../types'

interface Props {
  nodes: ConceptNode[]
  edges: CausalEdge[]
  nodeAlignments?: NodeAlignment[]
  edgeAlignments?: EdgeAlignment[]
  selectedNodeId: string | null
  onSelectNode: (nodeId: string) => void
}

const STATUS_STYLE: Record<
  NodeStatus | 'idle',
  { fill: string; stroke: string; badge: string; label: string; text: string }
> = {
  fluent_covered: {
    fill: '#ecfdf5',
    stroke: '#059669',
    badge: '#059669',
    label: 'FLUENT',
    text: '#065f46',
  },
  fluent_skip: {
    fill: '#fffbeb',
    stroke: '#d97706',
    badge: '#d97706',
    label: 'SKIP / HAND-WAVE',
    text: '#92400e',
  },
  acoustic_stumble: {
    fill: '#fef2f2',
    stroke: '#dc2626',
    badge: '#dc2626',
    label: 'STUMBLE',
    text: '#991b1b',
  },
  unmentioned: {
    fill: '#f1f5f9',
    stroke: '#94a3b8',
    badge: '#64748b',
    label: 'UNREACHED',
    text: '#475569',
  },
  idle: {
    fill: '#f8fafc',
    stroke: '#cbd5e1',
    badge: '#4338ca',
    label: 'READY',
    text: '#1e293b',
  },
}

export const ConceptDAG: React.FC<Props> = ({
  nodes,
  edges,
  nodeAlignments,
  edgeAlignments,
  selectedNodeId,
  onSelectNode,
}) => {
  const alignMap = useMemo(() => {
    const m = new Map<string, NodeAlignment>()
    nodeAlignments?.forEach((n) => m.set(n.node_id, n))
    return m
  }, [nodeAlignments])

  const edgeAlignMap = useMemo(() => {
    const m = new Map<string, EdgeAlignment>()
    edgeAlignments?.forEach((e) => m.set(`${e.source}->${e.target}`, e))
    return m
  }, [edgeAlignments])

  const layout = useMemo(() => {
    const byLevel = new Map<number, ConceptNode[]>()
    nodes.forEach((n) => {
      const lv = n.level ?? 0
      byLevel.set(lv, [...(byLevel.get(lv) ?? []), n])
    })
    const levels = Array.from(byLevel.keys()).sort((a, b) => a - b)
    const nodeW = 196
    const nodeH = 78
    const colGap = 40
    const rowGap = 24
    const padX = 18
    const padY = 20

    // Use a clean 2-row wrapped flow when > 4 columns so every node stays large & legible
    const wrapCols = levels.length > 4 ? Math.ceil(levels.length / 2) : levels.length
    const isWrapped = levels.length > 4
    const width = padX * 2 + wrapCols * nodeW + Math.max(0, wrapCols - 1) * colGap
    const maxRowsPerBand = Math.max(1, ...levels.map((l) => (byLevel.get(l) ?? []).length))
    const bandH = maxRowsPerBand * nodeH + Math.max(0, maxRowsPerBand - 1) * rowGap
    const bandGap = 46
    const height = isWrapped
      ? padY * 2 + bandH * 2 + bandGap
      : Math.max(190, padY * 2 + bandH)

    const pos = new Map<string, { x: number; y: number; band: number; col: number }>()
    levels.forEach((lv, idx) => {
      const band = isWrapped && idx >= wrapCols ? 1 : 0
      const col = isWrapped && idx >= wrapCols ? idx - wrapCols : idx
      const items = byLevel.get(lv) ?? []
      const colH = items.length * nodeH + Math.max(0, items.length - 1) * rowGap
      const bandTop = padY + band * (bandH + bandGap)
      const startY = bandTop + (bandH - colH) / 2
      items.forEach((node, rowIdx) => {
        pos.set(node.id, {
          x: padX + col * (nodeW + colGap),
          y: startY + rowIdx * (nodeH + rowGap),
          band,
          col,
        })
      })
    })
    return { pos, width: Math.max(660, width), height, nodeW, nodeH }
  }, [nodes])

  return (
    <div style={{ width: '100%', overflowX: 'auto' }}>
      <svg
        viewBox={`0 0 ${layout.width} ${layout.height}`}
        style={{ width: '100%', height: 'auto', display: 'block' }}
        role="img"
        aria-label="Causal concept dependency graph"
      >
        <defs>
          <marker id="arrow-default" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#94a3b8" />
          </marker>
          <marker id="arrow-green" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#059669" />
          </marker>
          <marker id="arrow-amber" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#d97706" />
          </marker>
        </defs>

        {/* Directed Causal Edges */}
        {edges.map((e) => {
          const p1 = layout.pos.get(e.source)
          const p2 = layout.pos.get(e.target)
          if (!p1 || !p2) return null
          const ea = edgeAlignMap.get(`${e.source}->${e.target}`)
          const stroke =
            ea?.status === 'covered' ? '#059669' : ea?.status === 'fluent_skip' ? '#d97706' : '#94a3b8'
          const marker =
            ea?.status === 'covered'
              ? 'url(#arrow-green)'
              : ea?.status === 'fluent_skip'
                ? 'url(#arrow-amber)'
                : 'url(#arrow-default)'
          const dash = ea?.status === 'fluent_skip' ? '6 4' : undefined

          let d: string
          let labelX: number
          let labelY: number
          if (p1.band === p2.band) {
            const x1 = p1.x + layout.nodeW
            const y1 = p1.y + layout.nodeH / 2
            const x2 = p2.x
            const y2 = p2.y + layout.nodeH / 2
            const mx = (x1 + x2) / 2
            d = `M ${x1} ${y1} C ${mx} ${y1}, ${mx} ${y2}, ${x2 - 2} ${y2}`
            labelX = mx
            labelY = (y1 + y2) / 2 - 7
          } else {
            // Smooth cross-band drop connector from top row bottom to bottom row top
            const x1 = p1.x + layout.nodeW / 2
            const y1 = p1.y + layout.nodeH
            const x2 = p2.x + layout.nodeW / 2
            const y2 = p2.y
            const my = (y1 + y2) / 2
            d = `M ${x1} ${y1} C ${x1} ${my}, ${x2} ${my}, ${x2} ${y2 - 2}`
            labelX = (x1 + x2) / 2
            labelY = my - 4
          }
          return (
            <g key={`${e.source}-${e.target}`}>
              <path
                d={d}
                fill="none"
                stroke={stroke}
                strokeWidth={ea?.status === 'fluent_skip' ? 2.6 : 2}
                strokeDasharray={dash}
                markerEnd={marker}
              />
              {ea?.status === 'fluent_skip' && (
                <text
                  x={labelX}
                  y={labelY}
                  textAnchor="middle"
                  fontSize="10"
                  fontWeight="700"
                  fill="#b45309"
                >
                  skipped
                </text>
              )}
            </g>
          )
        })}

        {/* Concept Nodes */}
        {nodes.map((node) => {
          const p = layout.pos.get(node.id)
          if (!p) return null
          const na = alignMap.get(node.id)
          const st = STATUS_STYLE[na ? na.status : 'idle']
          const isSelected = selectedNodeId === node.id
          const metricText = na
            ? na.status === 'acoustic_stumble'
              ? `${na.max_pause_s > 0 ? `${na.max_pause_s.toFixed(1)}s pause` : `${Math.round((na.wpm_ratio ?? 0.65) * 100)}% WPM`}`
              : na.local_wpm
                ? `${Math.round(na.local_wpm)} WPM`
                : '—'
            : `Level ${node.level}`

          return (
            <g
              key={node.id}
              transform={`translate(${p.x}, ${p.y})`}
              onClick={() => onSelectNode(node.id)}
              style={{ cursor: 'pointer' }}
            >
              <rect
                width={layout.nodeW}
                height={layout.nodeH}
                rx={11}
                fill={st.fill}
                stroke={isSelected ? '#4338ca' : st.stroke}
                strokeWidth={isSelected ? 3 : 1.75}
              />
              <rect x={10} y={9} width={Math.min(115, st.label.length * 6.8 + 12)} height={16} rx={8} fill={st.badge} />
              <text x={16} y={20} fontSize="9" fontWeight="800" fill="#ffffff" letterSpacing="0.04em">
                {st.label}
              </text>
              <text
                x={layout.nodeW - 10}
                y={20}
                textAnchor="end"
                fontSize="9.5"
                fontWeight="600"
                fill={st.text}
                fontFamily="DM Mono, monospace"
              >
                {metricText}
              </text>
              <foreignObject x={10} y={30} width={layout.nodeW - 20} height={38}>
                <div
                  style={{
                    fontSize: '12px',
                    fontWeight: 700,
                    color: '#0f172a',
                    lineHeight: '1.22',
                    overflow: 'hidden',
                    display: '-webkit-box',
                    WebkitLineClamp: 2,
                    WebkitBoxOrient: 'vertical',
                  }}
                >
                  {node.label}
                </div>
              </foreignObject>
            </g>
          )
        })}
      </svg>
    </div>
  )
}
