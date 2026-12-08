---
name: contribute-fix
description: Flotta-ágensként (boxon) a Mentat saját fájljában már helyben kijavított hibát felajánlja a nyilvános repónak hibajegyként vagy javító PR-ként — ugyanaz az eszköz és sorrend, mint az asztali ágensnél, a jóváhagyás a Telegram-hídon megy. Csak ha az upstream-hozzájárulás be van kapcsolva.
---

# /fleet:contribute-fix — javítás visszaküldése boxról

Ugyanaz a folyamat, mint az agy `contribute-fix` skilljében (`skills/contribute-fix/SKILL.hu.md` az
ágens repójában, vagy a Mentat-checkoutban): `.mentat/bin/mentat_contribute.py setting` (csak `on`
mellett) → helyi javítás → ajánlat: hibajegy vagy javító PR → `draft` → a tulajdonos igenje →
`post`. A boxon négy dolog más:

1. **A jóváhagyás a hídon megy.** A teljes piszkozatot (cél, cím, leírás, commit-üzenet, diff) szó
   szerint a tulajdonosnak küldd a szokásos Telegram-csatornádon (`send.mjs`), ne a pane-be írd;
   hosszú diffnél a `fix.patch` fájlt csatold. A `--owner-said` az ő bejövő üzenete szó szerint.
   Felügyelet nélkül semmi nem megy ki; ne találgass igent.
2. **Az eredeti fájlok helyben vannak:** a `~/src/mentat` (vagy `MENTAT_SRC`) checkout ugyanazon a
   verzión a diff alapja, nem kell klónozni.
3. **Ha magában a szerver-checkoutban javítottál** (flotta, híd, plugin a `~/src/mentat` alatt), a
   `draft --checkout ~/src/mentat` csak a checkout követett fájljait veti össze a kiadási taggel; a
   nem követett fájlok soha nem kerülnek bele.
4. **A `gh` a tulajdonos fiókja kell legyen.** Ha nincs `gh` vagy nincs bejelentkezve (4-es kilépés),
   ne jelentkezz be magad: a piszkozat a `.mentat/contrib/…` alatt marad, és ezt mondd el a
   tulajdonosnak. Biztonsági javítás (5-ös kilépés) soha nem nyilvános: a privát bejelentés linkjét küldd neki.
