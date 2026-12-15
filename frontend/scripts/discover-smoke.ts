import { normalizeDiscoverQueries, validateDiscoverInput } from '../src/lib/discoverInput.ts'
let failed = 0
function check(name: string, condition: boolean) {
  console.log(`${condition ? 'OK' : 'FAIL'} ${name}`)
  if (!condition) failed++
}
function rejected(name: string, action: () => unknown) {
  try { action(); check(name, false) } catch { check(name, true) }
}
const multi = validateDiscoverInput([' Logistik ', 'Software'], 'logistik; Handwerk', ' Berlin ', 300)
check('multiple industries survive request preparation, deduplicated case-insensitively', JSON.stringify(multi.queries) === JSON.stringify(['Logistik', 'Software', 'Handwerk']))
check('region normalized', multi.location === 'Berlin')
check('requested amount applies to current run', multi.target === 300 && multi.currentRunCeiling === 300)
check('one-result bounded audit allowed', validateDiscoverInput([], 'Software', 'Berlin', 1).currentRunCeiling === 1)
check('600 run maximum allowed', validateDiscoverInput([], 'Software', 'Berlin', 600).currentRunCeiling === 600)
check('ten industries accepted', normalizeDiscoverQueries(Array.from({ length: 10 }, (_, i) => `Branche ${i}`)).length === 10)
rejected('eleventh industry rejected', () => normalizeDiscoverQueries(Array.from({ length: 11 }, (_, i) => `Branche ${i}`)))
for (const target of [0, -1, 1.5, 601, 1000, 50000, 60000, NaN, Infinity]) rejected(`invalid target ${target}`, () => validateDiscoverInput([], 'Software', 'Berlin', target))
rejected('empty selection rejected', () => validateDiscoverInput([], '', 'Berlin', 1))
rejected('short branch rejected', () => validateDiscoverInput([], 'x', 'Berlin', 1))
rejected('oversized branch rejected', () => validateDiscoverInput([], 'x'.repeat(121), 'Berlin', 1))
rejected('missing region rejected', () => validateDiscoverInput([], 'Software', ' ', 1))
if (failed) throw new Error(`${failed} Discover checks failed`)
