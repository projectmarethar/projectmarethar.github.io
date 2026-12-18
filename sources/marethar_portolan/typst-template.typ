// Page of the public editions of the Marethar (PDF through Quarto and Typst).
// Fonts: EB Garamond (text) and Cinzel (titles, headings, folios), both SIL OFL.

#let font-main = "EB Garamond"
#let font-display = "Cinzel"
#let ink = rgb("#2b2621")
#let sea = rgb("#1f4e5f")
#let rule-color = rgb("#b9ad98")

#set page(
  width: 6in,
  height: 9in,
  margin: (inside: 0.8in, outside: 0.65in, top: 0.9in, bottom: 0.85in),
)

#set text(font: font-main, size: 10.5pt, fill: ink, lang: "en", hyphenate: true)
#set par(justify: true, leading: 0.62em, first-line-indent: 0pt)
#show par: set block(spacing: 0.9em)

// Chapters (level 1) open on a right-hand page; the first one opens where the body starts
#let first-chapter = state("first-chapter", true)
#show heading.where(level: 1): it => {
  context {
    if first-chapter.get() {
      first-chapter.update(false)
    } else {
      pagebreak(weak: true, to: "odd")
    }
  }
  v(4em)
  set align(center)
  set text(font: font-display, size: 20pt, weight: "regular", fill: sea, hyphenate: false)
  it.body
  v(0.6em)
  line(length: 30%, stroke: 0.6pt + rule-color)
  v(2.2em)
}
#show heading.where(level: 2): it => {
  v(1.2em)
  set text(font: font-display, size: 13pt, weight: "regular", fill: sea, hyphenate: false)
  block(it.body)
  v(0.4em)
}
#show heading.where(level: 3): it => {
  v(0.8em)
  set text(font: font-main, size: 11.5pt, weight: "semibold", style: "italic", hyphenate: false)
  block(it.body)
  v(0.2em)
}
#show heading.where(level: 4): it => {
  set text(font: font-main, size: 10.5pt, weight: "semibold", hyphenate: false)
  block(it.body)
}

#show list: set block(above: 0.8em, below: 0.8em)

#set table(
  stroke: (x, y) => if y == 0 { (bottom: 0.6pt + rule-color) } else { none },
  fill: (x, y) => if y > 0 and calc.even(y) { rgb("#f1ece3") } else { none },
  inset: (x: 5pt, y: 4pt),
)
#show table: set text(size: 9pt)
#show table: set par(justify: false)
#show table: set text(hyphenate: false)
#show table.cell.where(y: 0): set text(weight: "semibold")
#show figure.where(kind: table): it => block(width: 100%, it)

// Title page
#set page(numbering: none, footer: none, header: none)
#v(1.6in)
#align(center)[
  #text(font: font-display, size: 26pt, fill: sea, hyphenate: false)[$title$]
  $if(subtitle)$
  #v(0.8em)
  #text(font: font-main, size: 13pt, style: "italic")[$subtitle$]
  $endif$
  #v(1.2em)
  #line(length: 25%, stroke: 0.6pt + rule-color)
  #v(1.2em)
  #text(font: font-display, size: 10pt, tracking: 0.08em)[Version $version$]
  #v(4fr)
  #text(font: font-main, size: 11pt)[$for(by-author)$$it.name.literal$$sep$, $endfor$]
  #v(0.4em)
  #text(font: font-main, size: 9pt)[Released under CC BY-SA 4.0]
]
#pagebreak(to: "odd")

// Contents, with roman folios
#set page(
  numbering: "i",
  footer: context [
    #set text(font: font-display, size: 8pt)
    #align(if calc.odd(here().page()) { right } else { left })[#counter(page).display("i")]
  ],
)
#counter(page).update(1)

$if(toc)$
#show outline.entry.where(level: 1): it => {
  v(0.5em)
  strong(it)
}
#outline(title: text(font: font-display, size: 16pt, fill: sea)[$toc-title$], depth: $toc-depth$, indent: 1.2em)
#pagebreak(to: "odd")
$endif$

// Body, with arabic folios and the book title in the running head
#set page(
  numbering: "1",
  header: context {
    if counter(page).get().first() > 1 [
      #set text(font: font-display, size: 7.5pt, tracking: 0.06em, fill: luma(110))
      #align(if calc.odd(here().page()) { right } else { left })[$title$]
    ]
  },
  footer: context [
    #set text(font: font-display, size: 8pt)
    #align(if calc.odd(here().page()) { right } else { left })[#counter(page).display()]
  ],
)
#counter(page).update(1)

$body$
