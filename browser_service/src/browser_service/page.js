(() => {
  const SELECTOR =
    'a[href], button, input:not([type="hidden"]), select, textarea, summary, [role], [onclick], [tabindex]:not([tabindex="-1"]), [contenteditable="true"], h1, h2, h3'
  const SKIP_ROLES = new Set([
    "presentation", "none", "generic", "img", "group", "region", "main", "navigation", "banner",
    "contentinfo", "complementary", "form", "list", "listitem", "article", "document", "separator",
    "status", "alert", "dialog", "alertdialog", "tooltip", "table", "row", "cell", "rowgroup",
    "columnheader", "rowheader", "grid", "log", "timer", "note", "figure", "paragraph",
  ])
  const TAG_ROLES = {
    A: "link", BUTTON: "button", SELECT: "combobox", TEXTAREA: "textbox", SUMMARY: "button",
    H1: "heading", H2: "heading", H3: "heading",
  }
  const INPUT_ROLES = {
    checkbox: "checkbox", radio: "radio", submit: "button", button: "button", reset: "button",
    range: "slider", number: "spinbutton", search: "searchbox",
  }
  const KEEP_ATTRS = ["class", "id", "role", "href", "type", "name", "value", "placeholder", "for"]
  const TEST_ATTRS = ["data-testid", "data-test", "data-cy", "data-qa"]

  const SKIP_AREA = "footer, script, style, noscript, template"

  const clean = (text) => (text || "").replace(/\s+/g, " ").trim()
  const isField = (el) => ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName)
  const byRef = (ref) => document.querySelector(`[data-rw-ref="${ref}"]`)

  function role(el) {
    const explicit = clean(el.getAttribute("role")).split(" ")[0]
    if (explicit) return explicit
    if (el.tagName === "INPUT") {
      if (el.getAttribute("list") || el.getAttribute("aria-autocomplete")) return "combobox"
      return INPUT_ROLES[el.type] || "textbox"
    }
    if (TAG_ROLES[el.tagName]) return TAG_ROLES[el.tagName]
    if (el.hasAttribute("onclick") || el.hasAttribute("tabindex")) return "clickable"
    return ""
  }

  function label(el) {
    const ids = el.getAttribute("aria-labelledby")
    if (ids) {
      const text = clean(ids.split(" ").map((id) => document.getElementById(id)?.innerText).join(" "))
      if (text) return text
    }
    const aria = clean(el.getAttribute("aria-label"))
    if (aria) return aria
    if (el.labels && el.labels.length) return clean([...el.labels].map((l) => l.innerText).join(" "))
    return ""
  }

  function name(el) {
    const fromLabel = label(el)
    if (fromLabel) return fromLabel
    if (isField(el)) {
      const isButton = ["submit", "button", "reset"].includes(el.type)
      return clean(el.getAttribute("placeholder") || el.getAttribute("title") || (isButton ? el.value : ""))
    }
    return clean(el.innerText || el.getAttribute("title") || el.querySelector("img")?.alt).slice(0, 160)
  }

  function visible(el) {
    const rect = el.getBoundingClientRect()
    if (rect.width === 0 || rect.height === 0) return false
    return el.checkVisibility ? el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) : true
  }

  function testAttr(el) {
    for (const attr of TEST_ATTRS) {
      const value = el.getAttribute(attr)
      if (value) return { attr, value }
    }
    return null
  }

  function cssPath(el) {
    const parts = []
    while (el && el.nodeType === 1 && el !== document.body) {
      if (el.id && !/\d{3,}/.test(el.id) && document.querySelectorAll("#" + CSS.escape(el.id)).length === 1) {
        parts.unshift("#" + CSS.escape(el.id))
        break
      }
      let part = el.tagName.toLowerCase()
      const classes = [...el.classList].filter((c) => !/\d{3,}|^(active|hover|focus|selected|open|is-|has-)/.test(c))
      if (classes.length) part += "." + classes.slice(0, 2).map((c) => CSS.escape(c)).join(".")
      const siblings = el.parentElement ? [...el.parentElement.children].filter((s) => s.tagName === el.tagName) : []
      if (siblings.length > 1) part += `:nth-of-type(${siblings.indexOf(el) + 1})`
      parts.unshift(part)
      el = el.parentElement
    }
    return parts.join(" > ")
  }

  function snapshot(maxElements) {
    document.querySelectorAll("[data-rw-ref]").forEach((el) => el.removeAttribute("data-rw-ref"))
    const lines = []
    for (const el of document.querySelectorAll(SELECTOR)) {
      if (lines.length >= maxElements) break
      const elRole = role(el)
      if (!elRole || SKIP_ROLES.has(elRole) || !visible(el) || el.closest(SKIP_AREA)) continue
      const ref = "e" + (lines.length + 1)
      el.setAttribute("data-rw-ref", ref)
      let line = `[${ref}] ${elRole} "${name(el)}"`
      if (isField(el) && !["checkbox", "radio"].includes(el.type)) line += ` value="${clean(el.value).slice(0, 60)}"`
      if (elRole === "spinbutton" && !isField(el)) line += ` value="${clean(el.getAttribute("aria-valuetext") || el.innerText)}"`
      if (el.checked) line += " checked"
      if (el.disabled || el.getAttribute("aria-disabled") === "true") line += " disabled"
      if (el.getAttribute("aria-expanded")) line += ` expanded=${el.getAttribute("aria-expanded")}`
      lines.push(line)
    }
    return { lines, text: looseText() }
  }

  function looseText() {
    const lines = []
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
    while (walker.nextNode()) {
      const parent = walker.currentNode.parentElement
      const text = clean(walker.currentNode.data)
      if (text && !parent.closest(`[data-rw-ref], ${SKIP_AREA}`) && visible(parent)) lines.push(text)
    }
    return lines.join("\n")
  }

  function describe(ref) {
    const el = byRef(ref)
    if (!el) return null
    const text = isField(el) ? "" : clean(el.innerText)
    return {
      role: role(el),
      name: name(el),
      label: isField(el) ? label(el) : "",
      test: testAttr(el),
      text: text.length <= 40 ? text : "",
      css: cssPath(el),
    }
  }

  function cleanHtml(ref) {
    const source = ref ? byRef(ref) : document.body
    if (!source) return null
    const copy = source.cloneNode(true)
    copy.querySelectorAll("script, style, svg, noscript, iframe, link, meta, template").forEach((el) => el.remove())
    for (const el of [copy, ...copy.querySelectorAll("*")]) {
      for (const attr of [...el.attributes]) {
        const keep = KEEP_ATTRS.includes(attr.name) || attr.name.startsWith("data-") || attr.name.startsWith("aria-")
        if (!keep) el.removeAttribute(attr.name)
      }
    }
    return copy.outerHTML.replace(/\s+/g, " ").replace(/> </g, "><")
  }

  return { snapshot, describe, cleanHtml }
})()
