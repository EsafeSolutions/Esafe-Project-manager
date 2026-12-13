// Small, deterministic spreadsheet evaluator. No JavaScript/eval or network formulas.
export function cellValue(
  rows: string[][],
  row: number,
  col: number,
  seen = new Set<string>(),
): string {
  const raw = rows[row]?.[col] ?? '',
    key = row + ':' + col
  if (!raw.startsWith('=')) return raw
  if (seen.has(key)) return '#CYCLE!'
  const visited = new Set(seen).add(key)
  try {
    const lookup = (ref: string): number => {
      const m = /^([A-L])(\d{1,2})$/.exec(ref)
      if (!m) throw Error()
      const r = Number(m[2]) - 1,
        c = m[1]!.charCodeAt(0) - 65
      if (r < 0 || r >= rows.length || c >= rows[0]!.length) throw Error()
      const v = cellValue(rows, r, c, visited)
      if (v.startsWith('#')) throw Error()
      const n = Number(v || 0)
      if (!Number.isFinite(n)) throw Error()
      return n
    }
    let expr = raw
      .slice(1)
      .toUpperCase()
      .replace(/\s/g, '')
      .replace(
        /(SUM|AVERAGE|MIN|MAX)\(([A-L])(\d{1,2}):([A-L])(\d{1,2})\)/g,
        (_all, fn: string, a: string, b: string, c: string, d: string) => {
          const values: number[] = []
          for (let r = Number(b); r <= Number(d); r++)
            for (let k = a.charCodeAt(0); k <= c.charCodeAt(0); k++)
              values.push(lookup(String.fromCharCode(k) + r))
          if (!values.length) throw Error()
          const n =
            fn === 'SUM'
              ? values.reduce((s, v) => s + v, 0)
              : fn === 'AVERAGE'
                ? values.reduce((s, v) => s + v, 0) / values.length
                : fn === 'MIN'
                  ? Math.min(...values)
                  : Math.max(...values)
          return '(' + n + ')'
        },
      )
    expr = expr.replace(/[A-L]\d{1,2}/g, (ref) => '(' + lookup(ref) + ')')
    const tokens = expr.match(/(?:\d+(?:\.\d*)?|\.\d+)|[()+*/-]/g) || []
    if (tokens.join('') !== expr || tokens.length > 500) throw Error()
    let i = 0
    function atom(): number {
      const t = tokens[i++]
      if (t === '-') return -atom()
      if (t === '+') return atom()
      if (t === '(') {
        const v = add()
        if (tokens[i++] !== ')') throw Error()
        return v
      }
      if (!t || !/^\d|^\./.test(t)) throw Error()
      return Number(t)
    }
    function multiply(): number {
      let n = atom()
      while (tokens[i] === '*' || tokens[i] === '/') {
        const op = tokens[i++],
          v = atom()
        n = op === '*' ? n * v : n / v
      }
      return n
    }
    function add(): number {
      let n = multiply()
      while (tokens[i] === '+' || tokens[i] === '-') {
        const op = tokens[i++],
          v = multiply()
        n = op === '+' ? n + v : n - v
      }
      return n
    }
    const result = add()
    if (i !== tokens.length || !Number.isFinite(result)) throw Error()
    return String(Math.round(result * 1e8) / 1e8)
  } catch {
    return '#ERROR!'
  }
}
