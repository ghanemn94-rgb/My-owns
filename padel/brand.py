"""الاسم والشعار والألوان في مكان واحد. الصفحات والتقرير والفيديو تاخذ من هنا، وباقي الألوان في web/static/theme.css."""

from markupsafe import Markup

NAME = "Grow padel"
THEME = "#BDA6E6"       # لون شريط المتصفح في الجوال، نفس --bg في web/static/theme.css
NIGHT = "#190321"       # نفسه في الشاشات الغامقة، نفس --night

# الاسم مرسوم: الكرة مكان حرف o. الأصل في web/static/brand/logo.svg، ولو غيرت NAME ارسمه من جديد
MARK = Markup('<svg class="mk" viewBox="0 0 509.4 100" aria-hidden="true"><g fill="none" stroke="currentColor" stroke-width="12.6"><path d="M56.3 20.8 A28.7 28.7 0 1 0 63.7 43.5H37M84.3 75 V25M84.3 50.3 A19 19 0 0 1 103.3 31.3H106.7M268.9 25 V100M268.9 50a18.7 18.7 0 1 0 37.4 0a18.7 18.7 0 1 0 -37.4 0M326.9 50a18.7 18.7 0 1 0 37.4 0a18.7 18.7 0 1 0 -37.4 0M364.3 25 V75M387.1 50a18.7 18.7 0 1 0 37.4 0a18.7 18.7 0 1 0 -37.4 0M424.5 0 V75M478.1 62 A18.7 18.7 0 1 1 482.5 50V52M503.1 0 V75"/><path fill="currentColor" stroke="none" d="M203.6 47.2L212.3 75L225.4 75L239.8 25L226.7 25L218.6 53L209.9 25L197.3 25L188.6 53L180.5 25L167.4 25L181.8 75L194.9 75Z"/><path d="M445.1 52 H488.8" stroke-width="9.8"/></g><circle class="ball" cx="137.7" cy="50" r="25" fill="#DDF23F"/><path d="M127.7 27.1 C140.2 38.5 140.2 61.5 127.7 72.9" fill="none" stroke="#2A0F33" stroke-width="2.6"/></svg>')


def orb(base: str) -> Markup:
    """الشعار المجسم: كرة وحولها حرف G من ضوء. الضوء طبقة لحاله عشان يلف حول الكرة (الحركة في theme.css)."""
    return Markup('<div class="orb" aria-hidden="true"><img class="light" src="{0}/brand/light.webp" width="1000" height="1000" alt=""><img class="ball" src="{0}/brand/ball.webp" width="1000" height="1000" alt=""></div>').format(base)
