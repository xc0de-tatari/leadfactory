/**
 * Smoke tests: HTML editor, Snippets, imgbox, Signatur.
 * Run: npm run test:composer
 */
import { parseImgboxImageUrl } from '../src/lib/imgbox.ts'
import { repairComposeHtml, composeTextToHtml } from '../src/lib/emailComposerText.ts'
import { splitBodyHtml, mergeBodyHtml } from '../src/lib/emailTemplates.ts'
import {
  parseSignatureHtml,
  expandSignatureHtml,
  applySignatureImage,
  normalizeSignatureStorage,
  insertHtmlBlock,
  isSignatureEnabled,
  setSignatureEnabled,
} from '../src/lib/campaignSignature.ts'
import { placeholderToken } from '../src/lib/composerPlaceholders.ts'
import { insertVariable } from '../src/lib/emailTemplates.ts'

let fail = 0
const assert = (name: string, cond: boolean) => {
  if (!cond) {
    console.error('FAIL', name)
    fail++
  } else {
    console.log('OK', name)
  }
}

assert('imgbox: png direct', !!parseImgboxImageUrl('https://thumbs2.imgbox.com/abc/logo.png'))
assert('imgbox: html snippet', !!parseImgboxImageUrl('<img src="https://thumbs2.imgbox.com/abc/logo.png" />'))
assert('imgbox: .img ext', !!parseImgboxImageUrl('https://thumbs2.imgbox.com/abc/logo.img'))
assert(
  'imgbox: auto .png suffix',
  parseImgboxImageUrl('https://images2.imgbox.com/4e68eedd/b702a5a6') ===
    'https://images2.imgbox.com/4e68eedd/b702a5a6.png',
)
assert('imgbox: reject http', !parseImgboxImageUrl('http://thumbs2.imgbox.com/x.png'))

const sigUrl = 'https://thumbs2.imgbox.com/abc/logo.png'
const stored = applySignatureImage(sigUrl, '<p>Grüße</p><p><strong>Max</strong></p>')
const expanded = expandSignatureHtml(stored)
assert('signatur: expand table', expanded.includes('<table') && expanded.includes(sigUrl))

const round = normalizeSignatureStorage(expanded)
const p = parseSignatureHtml(round)
assert('signatur: roundtrip image', !!p.image?.url)
assert('signatur: roundtrip text', p.textHtml.includes('Max'))

const body = mergeBodyHtml({ anrede: '<p>Hi</p>', inhalt: '<p>Body</p>', signatur: stored })
const split = splitBodyHtml(body)
assert('body: split compact meta', split.signatur.includes('lf-sig-image'))

assert(
  'placeholder: insert at cursor',
  insertVariable('Hallo ', 'firma', 6) === `Hallo ${placeholderToken('firma')}`,
)
assert('placeholder: html block', insertHtmlBlock('<p>A</p>', '<p>{{firma}}</p>').includes('{{firma}}'))

assert('html: repair escaped', repairComposeHtml('&lt;p&gt;Test&lt;/p&gt;') === '<p>Test</p>')
assert('html: plain paragraphs', composeTextToHtml('A\n\nB').includes('<p>'))

const off = setSignatureEnabled(body, false)
assert('signatur: disable marker', !isSignatureEnabled(off))

console.log(fail ? `\n${fail} failed` : '\nAll composer checks passed')
process.exit(fail ? 1 : 0)
