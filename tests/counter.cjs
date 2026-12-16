const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')

// Run the real click handlers without starting the canvas renderer.
const nodes = {}
function element() {
  return {
    children: [], style: { setProperty() {} },
    append(...items) { this.children.push(...items) },
    replaceChildren() { this.children = [] },
    setAttribute() {}
  }
}
class Observer { observe() {} }
vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), {
  document: {
    getElementById: id => nodes[id] ??= element(),
    createElement: element, querySelector: element, querySelectorAll: () => []
  },
  ResizeObserver: Observer, IntersectionObserver: Observer,
  matchMedia: () => ({ matches: true }),
  requestAnimationFrame() {}, cancelAnimationFrame() {}, clearTimeout
})

const tabs = nodes.stops.children
assert.deepEqual(tabs.map(tab => tab.textContent), ['Brief', 'Plan', 'Build', 'Review', 'Finish'])
tabs.forEach((tab, i) => {
  tab.onclick()
  assert.equal(nodes.count.textContent, `Step ${i + 1} of ${tabs.length}`, tab.textContent)
})
