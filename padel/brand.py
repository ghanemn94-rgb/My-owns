"""الاسم والرمز في مكان واحد. الاسم مؤقت: لما تختاره غيّر NAME، ويتغير في الصفحات والتقرير والفيديو."""

from markupsafe import Markup

NAME = "بادل"
THEME = "#BDA6E6"       # لون شريط المتصفح في الجوال، نفس --bg في web/static/theme.css
MARK = Markup('<svg class="mk" viewBox="0 0 34 24" aria-hidden="true"><path d="M32 21C30 2 17 2 14 19" fill="none" stroke="currentColor" stroke-width="3.500" stroke-linecap="round"/><circle cx="8" cy="17" r="6.500" fill="var(--hot)"/></svg>')
