#let paper(title, body) = {
  let navy = rgb("#16344a")
  let sea = rgb("#007664")
  set page(paper: "a4", margin: (x: 23mm, top: 24mm, bottom: 22mm),
    header: [#set text(8pt,fill:navy,font:"Libertinus Serif")
    ROBOTICS   /   COMPUTATIONAL STUDY #h(1fr) GEOMETRIC MEMORY  /  RESEARCH DRAFT #line(length:100%,stroke:0.45pt+navy)],
    footer: context [#set text(size:8pt,fill:navy); 23 December 2026  #h(1fr) RESEARCH DRAFT    /    #counter(page).display("1")])
  set text(font:"Libertinus Serif",size:10.7pt,fill:rgb("#1c2a36"),lang:"en")
  set par(leading:.57em,justify:true)
  set heading(numbering:none)
  show heading: set text(fill:navy)
  show heading.where(level:1): set text(size:17pt)
  show heading.where(level:2): set text(size:12pt,fill:sea)
  show raw: set text(size:9pt)
  text(8.8pt,fill:sea,weight:"bold")[RESEARCH ARTICLE   /   SIMULATION AND SENSOR REPLAY   /   NOT PEER REVIEWED]
  v(2.2mm)
  text(21pt,fill:navy,weight:"bold")[#title]
  v(1.6mm)
  body
}
#let navy = rgb("#16344a")
#let sea = rgb("#007664")
#let caption(body) = block(width:100%,inset:(left:3mm),stroke:(left:1.6pt+sea))[
  #set text(size:9pt,fill:navy)
  #body
]
#let tab = table.with(inset:5pt, stroke:(x,y)=>(bottom:0.4pt+rgb("#ced8df")),fill:(x,y)=>if y==0 {rgb("#eaf1f4")})
#let data(header,..items) = align(center)[
  #set text(size:9.55pt)
  #tab(columns:header.len(),align:(x,y)=>if x==0 {left} else {right},..header,..items.pos())
]
#let ref(n,body) = block(below:3pt)[#text(fill:sea,weight:"bold")[#n.] #body]
