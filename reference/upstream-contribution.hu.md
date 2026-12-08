# Upstream-hozzájárulás — az egy kérdés telepítéskor és frissítéskor

[English](upstream-contribution.md)

Újrahasználható lépés az első telepítéshez és a frissítéshez. A beállítás a `mentat.json`
`agent.upstream_contributions` kulcsa; **ha nincs ott, kikapcsolt**. **Egyszer** kérdezz rá: ha a
kulcs már ott van (igaz vagy hamis), a FELHASZNÁLÓ már válaszolt, ne kérdezd újra. Frissítéskor csak
akkor kérdezz, ha a kulcs hiányzik.

## A kérdés (a FELHASZNÁLÓ szavaival és megszólításával)

> Egy választható dolog: ha magában a Mentatban hibába futok, azt itt amúgy is kijavítom. Fel is
> ajánlhatom a javítást a Mentat fejlesztőinek, hibajelentésként vagy kész javításként. A saját
> GitHub-fiókodból menne, a titkok, e-mailek, útvonalak és nevek kitakarításával, és **csak azután,
> hogy pontosan láttad, mi menne ki, és igent mondtál**, minden egyes alkalommal. Felajánljam ezt?
> (Bármikor átállíthatod.)

## A válasz rögzítése

- Igen: `python3 -I .mentat/bin/mentat_contribute.py setting on`
- Nem, vagy nincs egyértelmű válasz: `python3 -I .mentat/bin/mentat_contribute.py setting off`

Mindkét esetben írd be, hogy a kulcs jelezze: a kérdés elhangzott. A bekapcsolás önmagában semmit
nem küld el: minden hozzájáruláshoz külön igen kell (`skills/contribute-fix`). A beállítás nélkül is
lehet hibajelentés (`skills/bug-report`), ha a FELHASZNÁLÓ kéri.
