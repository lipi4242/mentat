"""The one Bash a checkout without its guard tools may run (#315 follow-up): UPGRADE step 2's
download line, in exactly its documented shape. FETCH is python source that defines fetch(command)
-> bool; szerep_hook.py puts it into the settings.json fallback (a `python3 -I -c` in a double-quoted
sh string, so it holds no double quote, dollar, backtick or backslash).

Allowed: `curl` + only the documented flags (-fsSL, --fail-early, --create-dirs), then one or more
`-o <dest> <url>` triples, optionally followed by `&& python3 -I .mentat/bin/mentat_upgrade.py plan
--lang hu|en`. <dest> starts with .mentat/ (no ..); <url> is raw.githubusercontent.com/lipi4242/mentat
at a vX.Y.Z tag, under reference/manifest/, reference/bekotes/, skills/ or release.json (no ..). A
token is bare or wholly double-quoted; one brace list may be the url's last segment, inside quotes only
(curl expands it before dropping dot segments, so no .. anywhere). Any character
for chaining, substitution, redirection, globbing or quoting tricks (; | & < > ( ) $ backtick
backslash newline tab single-quote * ? [ ] ~) is a deny, and so is anything not in this shape.
"""

FETCH = """
Q=chr(34)
B=set(';|&<>()*?[]~{}'+chr(36)+chr(96)+chr(92)+chr(10)+chr(13)+chr(9)+chr(39))
U='https://raw[.]githubusercontent[.]com/lipi4242/mentat/v[0-9]+[.][0-9]+[.][0-9]+/(reference/(manifest|bekotes)/|skills/|release[.]json)'
P='([A-Za-z0-9_./-]*|([A-Za-z0-9_./-]*/)?[{][A-Za-z0-9_.,/-]+[}])'
def un(x):
    if Q not in x:
        return x,False
    return (x[1:-1],True) if len(x)>2 and x[0]==Q and x[-1]==Q and Q not in x[1:-1] else (None,False)
def fetch(c):
    a,_,b=c.partition(' && ')
    if b and not re.fullmatch('python3 -I [.]mentat/bin/mentat_upgrade[.]py plan --lang (hu|en)',b):
        return False
    k=a.split(' ')
    if k[:1]!=['curl']:
        return False
    k=k[1:]
    while k and k[0] in ('-fsSL','--fail-early','--create-dirs'):
        k=k[1:]
    if not k or len(k)%3:
        return False
    for j in range(0,len(k),3):
        (d,dq),(u,uq)=un(k[j+1]),un(k[j+2])
        if k[j]!='-o' or d is None or u is None or '..' in d or '..' in u:
            return False
        bare=u.replace('{','').replace('}','').replace(',','') if uq else u
        if any(ch in B for ch in k[j]+d+bare):
            return False
        if not re.fullmatch('[.]mentat/[A-Za-z0-9_.#/-]+',d) or not re.fullmatch(U+P,u):
            return False
    return True
"""

