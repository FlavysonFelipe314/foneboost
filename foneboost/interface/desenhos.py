"""Ilustrações próprias dos aparelhos, em SVG. Não usam fotos de fabricantes."""
COLORS = {
    "Preto": ("#5B616D", "#2A2D35", "#121419"), "Branco": ("#FFFFFF", "#E4E7ED", "#B4BAC6"),
    "Azul": ("#A9C4F2", "#5E86CB", "#2F4F8C"), "Rosa": ("#FFDCE2", "#EFA9B6", "#BB6C7C"),
    "Verde": ("#C5DFD0", "#7FAE95", "#456F5A"),
}


def _defs(c):
    light, mid, dark = c
    return f'''<defs>
<linearGradient id="v" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{light}"/><stop offset="0.45" stop-color="{mid}"/><stop offset="1" stop-color="{dark}"/></linearGradient>
<linearGradient id="d" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{light}"/><stop offset="0.5" stop-color="{mid}"/><stop offset="1" stop-color="{dark}"/></linearGradient>
<linearGradient id="i" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{dark}"/><stop offset="1" stop-color="{mid}"/></linearGradient>
<radialGradient id="s" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#000000" stop-opacity="0.45"/><stop offset="1" stop-color="#000000" stop-opacity="0"/></radialGradient>
<linearGradient id="t" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#6B717D"/><stop offset="1" stop-color="#1B1D23"/></linearGradient>
</defs>'''


def _bud(x, y, flip, angle):
    return f'''<g transform="translate({x} {y}) scale({flip} 1) rotate({angle})">
<g transform="translate(-40 28) rotate(42)"><rect x="-17" y="-22" width="34" height="26" rx="10" fill="url(#i)"/><ellipse cx="0" cy="12" rx="25" ry="21" fill="url(#t)"/><ellipse cx="0" cy="23" rx="10" ry="6" fill="#0B0C0F"/><path d="M-17 5 Q-10 -4 2 -4" stroke="#FFFFFF" stroke-opacity="0.3" stroke-width="3" fill="none" stroke-linecap="round"/></g>
<path d="M-46 -8 C-48 -48 -10 -66 24 -54 C56 -42 62 -4 46 26 C32 52 -6 56 -28 40 C-40 31 -45 12 -46 -8Z" fill="url(#d)"/>
<ellipse cx="13" cy="-9" rx="29" ry="32" fill="url(#v)" transform="rotate(-18 13 -9)"/>
<path d="M-32 -20 C-28 -42 -8 -52 12 -50" stroke="#FFFFFF" stroke-opacity="0.55" stroke-width="5" fill="none" stroke-linecap="round"/>
<rect x="30" y="20" width="11" height="4" rx="2" fill="#0B0C0F" fill-opacity="0.55" transform="rotate(-50 35 22)"/></g>'''


def _buds():
    return f'''<ellipse cx="200" cy="292" rx="140" ry="16" fill="url(#s)"/>
<rect x="88" y="150" width="224" height="140" rx="68" fill="url(#v)"/>
<path d="M90 206 Q200 220 310 206" stroke="#000000" stroke-opacity="0.35" stroke-width="2.5" fill="none"/>
<path d="M118 176 Q150 158 200 158 Q236 158 258 164" stroke="#FFFFFF" stroke-opacity="0.45" stroke-width="5" fill="none" stroke-linecap="round"/>
<circle cx="200" cy="238" r="4" fill="#FF6A2B"/>
{_bud(122, 84, 1, -8)}{_bud(278, 84, -1, -8)}'''


def _stick(x, flip):
    return f'''<g transform="translate({x} 92) scale({flip} 1)">
<path d="M-4 0 C-4 0 26 4 26 30 L26 88 Q26 101 13 101 Q0 101 0 88 L-2 34Z" fill="url(#d)"/>
<rect x="6" y="90" width="14" height="4" rx="2" fill="#0B0C0F" fill-opacity="0.5"/>
<g transform="translate(-34 8) rotate(62)"><ellipse cx="0" cy="14" rx="20" ry="17" fill="url(#t)"/><ellipse cx="0" cy="23" rx="8" ry="5" fill="#0B0C0F"/></g>
<path d="M-34 -2 C-36 -34 -4 -46 14 -34 C32 -22 32 12 18 28 C6 40 -14 36 -24 24 C-31 16 -33 8 -34 -2Z" fill="url(#v)"/>
<path d="M-23 -8 C-20 -24 -8 -31 4 -29" stroke="#FFFFFF" stroke-opacity="0.55" stroke-width="5" fill="none" stroke-linecap="round"/></g>'''


def _stems():
    return f'''<ellipse cx="200" cy="292" rx="130" ry="15" fill="url(#s)"/>{_stick(104, 1)}{_stick(296, -1)}
<rect x="136" y="126" width="128" height="164" rx="48" fill="url(#v)"/>
<path d="M137 182 Q200 192 263 182" stroke="#000000" stroke-opacity="0.35" stroke-width="2.5" fill="none"/>
<path d="M154 160 Q162 138 190 136" stroke="#FFFFFF" stroke-opacity="0.45" stroke-width="5" fill="none" stroke-linecap="round"/>
<circle cx="200" cy="216" r="4" fill="#FF6A2B"/>'''


def _over():
    cup = '''<g transform="translate({x} 190) scale({f} 1)"><rect x="6" y="-58" width="40" height="116" rx="20" fill="#17191E"/><rect x="-36" y="-66" width="56" height="132" rx="28" fill="url(#d)"/><path d="M-24 -36 Q-20 -52 -4 -56" stroke="#FFFFFF" stroke-opacity="0.5" stroke-width="5" fill="none" stroke-linecap="round"/></g>'''
    return f'''<ellipse cx="200" cy="288" rx="130" ry="13" fill="url(#s)"/>
<path d="M92 170 C84 66 142 26 200 26 C258 26 316 66 308 170" stroke="url(#v)" stroke-width="22" fill="none" stroke-linecap="round"/>
<path d="M122 104 C136 62 166 48 200 48 C234 48 264 62 278 104" stroke="#17191E" stroke-width="13" fill="none" stroke-linecap="round"/>
{cup.format(x=92, f=1)}{cup.format(x=308, f=-1)}'''


def _wired():
    return f'''<ellipse cx="200" cy="292" rx="90" ry="10" fill="url(#s)"/>
<path d="M118 110 C126 200 200 170 200 236 M282 110 C274 200 200 170 200 236 M200 236 L200 262" stroke="url(#d)" stroke-width="6" fill="none" stroke-linecap="round"/>
<rect x="190" y="250" width="20" height="30" rx="7" fill="url(#v)"/><rect x="196" y="278" width="8" height="14" rx="3" fill="#C9A45C"/>
{_bud(122, 78, 1, -8)}{_bud(278, 78, -1, -8)}'''


def _speaker():
    return '''<ellipse cx="200" cy="290" rx="110" ry="13" fill="url(#s)"/>
<rect x="110" y="24" width="180" height="264" rx="44" fill="url(#d)"/>
<circle cx="200" cy="196" r="62" fill="#15171C"/><circle cx="200" cy="196" r="48" fill="url(#t)"/><circle cx="200" cy="196" r="17" fill="#15171C"/>
<circle cx="200" cy="86" r="30" fill="#15171C"/><circle cx="200" cy="86" r="17" fill="url(#t)"/>
<path d="M130 70 Q132 44 158 42" stroke="#FFFFFF" stroke-opacity="0.45" stroke-width="5" fill="none" stroke-linecap="round"/>'''


def _screen(laptop):
    base = ('<path d="M46 236 L354 236 L338 262 Q334 268 326 268 L74 268 Q66 268 62 262 Z" fill="url(#v)"/>'
            if laptop else '<rect x="184" y="236" width="32" height="30" fill="url(#i)"/>'
            '<rect x="136" y="262" width="128" height="10" rx="5" fill="url(#v)"/>')
    bars = "".join(f'<rect x="{128 + i * 21}" y="{140 - h}" width="9" height="{2 * h}" rx="4.5" fill="#FF6A2B"/>'
                   for i, h in enumerate((10, 24, 40, 20, 46, 30, 14)))
    return f'''<ellipse cx="200" cy="280" rx="160" ry="11" fill="url(#s)"/>
<rect x="72" y="44" width="256" height="192" rx="16" fill="url(#d)"/><rect x="82" y="54" width="236" height="172" rx="9" fill="#111318"/>{bars}{base}'''


def art(kind, color="Preto"):
    body = {"buds": _buds, "stems": _stems, "over": _over, "wired": _wired, "speaker": _speaker, "virtual": _speaker,
            "laptop": lambda: _screen(True), "screen": lambda: _screen(False)}[kind]()
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 310">{_defs(COLORS[color])}{body}</svg>')
