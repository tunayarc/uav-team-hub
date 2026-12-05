// Narrow screens: the tab strip scrolls sideways; keep the current tab in view.
document.querySelector("nav.views [aria-current=page]")?.scrollIntoView({block: "nearest", inline: "nearest"});
