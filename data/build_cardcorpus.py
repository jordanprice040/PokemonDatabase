"""Rebuilds data/cardcorpus.txt (Japanese), data/cardcorpus_en.txt (English) and data/cardcorpus_more.txt (pictures printed in neither) from a copy of https://github.com/cardcorpus/pokemon-card-dataset (CC BY 4.0, credit "CardCorpus").

    git clone --depth 1 https://github.com/cardcorpus/pokemon-card-dataset ../pokemon-card-dataset
    python data/build_cardcorpus.py ../pokemon-card-dataset

Japanese promos, special cards, decks and boxes that the other lists lack, and English reprints that tcg.txt lacks: World Championships decks, Prize Packs, kits and trophy cards. From other languages only cards whose picture was never printed in English or Japanese (ABROAD). Only names, numbers, sets, years, versions and where a card was given out are taken: no card text and no pictures.
Collections store entry ids, so a rebuild that would lose one is refused.
"""
from __future__ import annotations
import json, re, sys, unicodedata
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from finder.tcg import TONGUES, cardcorpus

# Its name for the set -> the short name in our ids (its own name where there is none).
SETS = {"platinum-promos": "DPt-P", "legend-promos": "L-P", "black-white-promos": "BW-P", "xy-promos": "XY-P", "sun-moon-promos": "SM-P", "p-promos": "P", "t-promos": "T", "play-promos": "PLAY", "j-promos": "J", "ppp-promos": "PPP",
        "promo-card-pack-25th-anniversary-edition": "S8a-P"} | dict.fromkeys("""miscellaneous-promos corocoro-comics how-i-became-a-pokemon-card all-card-calendar-1998 tropical-mega-battle vending-series-0-1997-world-hobby-fair vending-sheet-1 vending-sheet-2
        vending-sheet-3 southern-islands neo-premium-file-1 neo-premium-file-2 neo-premium-file-3 pikachu-world-collection pikachu-s-new-friends leaders-pokemon-movie-limited-edition theater-limited-vs-pack mcdonald-s-pokemon-e-minimum-pack
        movie-commemoration-random-pack movie-commemoration-vs-pack movie-commemoration-vs-pack-sky-splitting-deoxys movie-commemoration-vs-pack-aura-s-lucario movie-commemoration-vs-pack-sea-s-manaphy 10th-movie-commemoration-set
        11th-movie-commemoration-set melee-pokemon-scramble pokepark-blue pokepark-forest 2009-energies mega-evolution-energies""".split())
# Decks, boxes and small sets, oldest first. Two can share a printed code, so the ids use its name for the set.
DECKS = """cerulean-city-gym-deck pewter-city-gym-deck celadon-city-gym-deck vermilion-city-gym-deck quick-starter-gift-set cinnabar-city-gym-deck saffron-city-gym-deck intro-pack-bulbasaur intro-pack-squirtle
        intro-pack-neo-chikorita intro-pack-neo-totodile pokemon-e-starter-deck mudkip-constructed-starter-deck torchic-constructed-starter-deck treecko-constructed-starter-deck flygon-constructed-starter-deck
        salamence-constructed-starter-deck aqua-deck-kit magma-deck-kit gift-box-latias gift-box-latios metagross-constructed-starter-deck venusaur-charizard-blastoise-random-constructed-starter-decks
        deoxys-constructed-starter-deck rayquaza-constructed-starter-deck black-deck-kit silver-deck-kit emerald-gift-box-deoxys emerald-gift-box-rayquaza fighting-quick-construction-pack fire-quick-construction-pack
        grass-quick-construction-pack lightning-quick-construction-pack psychic-quick-construction-pack water-quick-construction-pack feraligatr-constructed-starter-deck meganium-constructed-starter-deck
        typhlosion-constructed-starter-deck mirage-s-mew-constructed-starter-deck master-kit-bulbasaur master-kit-side-deck master-kit-torchic holon-research-tower-fire-quarter-deck holon-research-tower-lightning-quarter-deck
        holon-research-tower-water-quarter-deck mew-lucario-gift-box-crawdaunt mew-lucario-gift-box-lucario mew-lucario-gift-box-mew mew-lucario-gift-box-mightyena mew-lucario-gift-box-pokemon
        earth-s-groudon-ex-constructed-starter-deck ocean-s-kyogre-ex-constructed-starter-deck imprison-gardevoir-ex-constructed-standard-deck shockwave-tyranitar-ex-constructed-standard-deck entry-pack
        bastiodon-the-defender-rampardos-the-attacker-constructed-half-decks dialga-palkia-lv-x-constructed-standard-decks magmortar-vs-electivire-deck-kit entry-pack-08 heatran-vs-regigigas-deck-kit
        giratina-vs-dialga-deck-kit-dialga giratina-vs-dialga-deck-kit-giratina dpt-entry-pack-dialga dpt-entry-pack-giratina dpt-entry-pack-palkia dpt-gift-box-chimchar dpt-gift-box-pikachu dpt-gift-box-piplup
        dpt-gift-box-turtwig infernape-vs-gallade-sp-deck-kit-gallade infernape-vs-gallade-sp-deck-kit-infernape garchomp-vs-charizard-sp-deck-kit-charizard garchomp-vs-charizard-sp-deck-kit-garchomp
        mewtwo-lv-x-collection-pack regigigas-lv-x-collection-pack shaymin-lv-x-collection-pack arceus-lv-x-deck-grass-fire arceus-lv-x-deck-lightning-psychic battle-starter-deck-blastoise battle-starter-deck-magmortar
        battle-starter-deck-raichu battle-starter-deck-torterra leafeon-vs-metagross-expert-deck-leafeon leafeon-vs-metagross-expert-deck-metagross journey-partners beginning-set-black-white cobalion-battle-strength-deck
        terrakion-battle-strength-deck virizion-battle-strength-deck battle-theme-deck-victini beginning-set-black-white-2 reshiram-ex-battle-strength-deck zekrom-ex-battle-strength-deck battle-gift-set-thundurus-vs-tornadus
        beginning-set-pikachu garchomp-half-deck hydreigon-half-deck keldeo-battle-strength-deck national-beginning-set master-deck-build-box-ex team-plasma-powered-half-deck black-kyurem-ex-battle-strength-deck
        white-kyurem-ex-battle-strength-deck everyone-s-exciting-battle team-plasma-battle-gift-set blastoise-kyurem-ex-combo-deck mewtwo-vs-genesect-deck-kit-genesect mewtwo-vs-genesect-deck-kit-mewtwo xy-beginning-set
        xerneas-half-deck yveltal-half-deck m-charizard-ex-mega-battle-deck super-legend-set-xerneas-ex-yveltal-ex m-rayquaza-ex-mega-battle-deck emboar-ex-vs-togekiss-ex-battle-starter-set m-master-deck-build-box-power-style
        m-master-deck-build-box-speed-style noivern-break-evolution-pack raichu-break-evolution-pack golduck-break-palkia-ex-combo-deck fire-lightning-battle-strength-set grass-fighting-battle-strength-set
        water-psychic-battle-strength-set 20th-anniversary-starter-pack m-audino-ex-mega-battle-deck zygarde-ex-perfect-battle-deck decidueye-gx-incineroar-gx-primarina-gx-starter-sets premium-trainer-box
        rockruff-full-power-deck tapu-bulu-gx-enhanced-starter-set ash-vs-team-rocket-battle-set solgaleo-gx-lunala-gx-legendary-starter-set ultra-sun-ultra-moon-premium-trainer-box ultra-sun-ultra-moon-deck-build-boxes
        gx-starter-decks flareon-gx-vaporeon-gx-jolteon-gx-starter-sets tag-team-gx-premium-trainer-box trainer-battle-decks tag-team-gx-deck-build-box sun-moon-family-pokemon-card-game great-detective-pikachu
        tag-team-gx-starter-sets extra-regulation-box fighting-starter-set-v fire-starter-set-v grass-starter-set-v lightning-starter-set-v water-starter-set-v sword-shield-premium-trainer-box zacian-zamazenta-box
        v-starter-decks vmax-special-set blastoise-vmax-starter-set charizard-vmax-starter-set-december-2020 venusaur-starter-set-vmax single-strike-rapid-strike-premium-trainer-boxes
        silver-lance-jet-black-spirit-jumbo-pack-set eevee-heroes-vmax-special-set gengar-vmax-high-class-deck inteleon-vmax-high-class-deck sword-shield-family-pokemon-card-game v-union-special-card-sets
        zacian-zamazenta-vs-eternatus-special-deck-set 25th-anniversary-golden-box start-deck-100 25th-anniversary-creatures-deck charizard-vstar-vs-rayquaza-vmax-special-deck-set fuecoco-ampharos-ex-starter-set-ex
        premium-trainer-box-ex quaxly-mimikyu-ex-starter-set-ex sprigatito-lucario-ex-starter-set-ex ex-starter-set-pikachu-ex-pawmot ex-special-set sv-ex-start-decks ruler-of-the-black-flame-deck-build-box
        mewtwo-ex-starter-set-terastal skeledirge-ex-starter-set-terastal pokemon-tcg-classic-blastoise pokemon-tcg-classic-charizard pokemon-tcg-classic-venusaur svg-special-deck-set
        ancient-koraidon-ex-starter-deck-build-set future-miraidon-ex-starter-deck-build-set pokemon-card-game-battle-academy chien-pao-ex-battle-master-deck terastal-charizard-ex-battle-master-deck generations-start-decks
        battle-partners-deck-build-box ex-starter-set-steven-s-beldum-metagross-ex marnie-s-morpeko-grimmsnarl-ex-starter-set-ex premium-trainer-box-mega mega-diancie-ex-starter-set-mega
        start-deck-100-battle-collection-corociao-version eevee-ex-starter-set-ex sprigatito-meowscarada-ex-starter-set-ex zorua-zoroark-ex-starter-set-ex special-deck-set-mega aura-seeker charizard-vmax-starter-set
        grimmsnarl-vmax-starter-set dialga-ex-aegislash-ex-hyper-metal-chain-deck steelix-constructed-standard-deck tyranitar-constructed-standard-deck""".split()
# Sets another list has most of: only the numbers it lacks, under the set name already used there.
REST = {"sword-shield-promos": ("S-P", "S-P"), "scarlet-violet-promos": ("SV-P", "スカーレット&バイオレット プロモカード (SV-P)"), "mega-evolution-promos": ("M-P", "メガ プロモカード (M-P)")}
# Cards that the other lists leave out of a set they cover (the first set's Charizard is in catalog.json): its name for the set -> our set name, and its ids for the cards ("001-": all after 001).
MISSING = {"adv-expansion-pack": ("ADV1", "拡張パック (ADV1)", "darkness-energy metal-energy"),
           "pokemon-vs": ("VS1", "ポケモンカード★VS (VS1)", "142"),
           "pokemon-web": ("web1", "ポケモンカード★web (web1)", "039"),
           "bandit-ring": ("XY7", "バンデットリング (XY7)", "094 095 096 097"),
           "enhanced-expansion-pack-sun-moon": ("SM1p", "サン＆ムーン (SM1p)", "069 070 071 072 073"),
           "facing-a-new-trial": ("SM2p", "新たなる試練の向こう (SM2p)", "066"),
           "islands-await-you": ("SM2K", "キミを待つ島々 (SM2K)", "062"),
           "ultradimensional-beasts": ("SM4A", "超次元の暴獣 (SM4A)", "062"),
           "rebellion-crash": ("S2", "反逆クラッシュ (S2)", "106 107 108 109 110 111 112 113 114 115"),
           "shiny-star-v": ("S4a", "シャイニースターV (S4a)", "327 328 329 330"),
           "matchless-fighters": ("S5a", "双璧のファイター (S5a)", "096"),
           "blue-sky-stream": ("S7R", "蒼空ストリーム (S7R)", "090"),
           "25th-anniversary-collection": ("S8a", "25th アニバーサリーコレクション (S8a)", "026 027 028 030"),
           "vstar-universe": ("S12a", "VSTARユニバース (S12a)", "251 252 253 254"),
           "start-deck-100-corocoro-comic-version": ("SN", "SN", "lig"),
           "2023-pokemon-world-championships-yokohama-deck-pikachu": ("WCS23", "ポケモンワールドチャンピオンシップス2023横浜 記念デッキ「ピカチュウ」 (WCS23)", "001-")}
HAVE = {("miscellaneous-promos", "ancient-mew", "cosmos-holo")}         # already in tcg.txt
# Lists elsewhere that give the same names for the same numbers, compared on 1 January 2027.
SEREBII, POKEWIKI, BULBAPEDIA = "https://www.serebii.net/card/{}/", "https://www.pokewiki.de/{}_(TCG)", "https://bulbapedia.bulbagarden.net/wiki/{}_(TCG)"
CHECKED = {"DPt-P": [(SEREBII.format("dpt-p"), "1-51")], "L-P": [(SEREBII.format("lpromos"), "1-79")], "P": [(SEREBII.format("ppromos"), "1-47")],
           "BW-P": [(SEREBII.format("bwpromo"), "1-24, 32-131"), (POKEWIKI.format("BW-P_Promotional_cards"), "132-236")],
           "XY-P": [(SEREBII.format("xypromo"), "1-123"), (POKEWIKI.format("XY-P_Promotion_Cards"), "124-266")],
           "SM-P": [(SEREBII.format("smpromo"), "1-15, 17-136"), (POKEWIKI.format("SM-P_Promotion_Cards"), "137-292")],
           "aura-seeker": [(SEREBII.format("auraseeker"), "1-114")], "tapu-bulu-gx-enhanced-starter-set": [(SEREBII.format("startersettapubulugx"), "1-21")],
           "golduck-break-palkia-ex-combo-deck": [(SEREBII.format("breakcombodeckgolduckbreakpalkiaex"), "1-16")], "m-audino-ex-mega-battle-deck": [(SEREBII.format("perfectbattledeck60megaaudinoex"), "1-26")],
           "zygarde-ex-perfect-battle-deck": [(SEREBII.format("perfectbattledeck60zygardeex"), "1-2, 4-19")], "m-rayquaza-ex-mega-battle-deck": [(SEREBII.format("megabattledeckmrayquazaex"), "1-18")],
           "m-charizard-ex-mega-battle-deck": [(SEREBII.format("megabattledeckmcharizardex"), "1-21")], "team-plasma-powered-half-deck": [(SEREBII.format("teamplasmapowerdeck"), "1-17")],
           "hydreigon-half-deck": [(SEREBII.format("hydreigondeck"), "1-15")], "garchomp-half-deck": [(SEREBII.format("garchompdeck"), "1-7, 9-15")],
           "dialga-ex-aegislash-ex-hyper-metal-chain-deck": [(SEREBII.format("hypermetalchaindeck"), "1-18")], "master-kit-bulbasaur": [(BULBAPEDIA.format("Master_Kit"), "all")],
           "master-kit-torchic": [(BULBAPEDIA.format("Master_Kit"), "all")], "master-kit-side-deck": [(BULBAPEDIA.format("Master_Kit"), "all")],
           "entry-pack": [(BULBAPEDIA.format("Entry_Pack"), "all")], "quick-starter-gift-set": [(BULBAPEDIA.format("Quick_Starter_Gift_Set"), "all")],
           "vending-sheet-1": [(SEREBII.format("vendingmachineset1"), "all")], "vending-sheet-2": [(BULBAPEDIA.format("Vending_Machine_cards"), "all")]}
# the Traditional Chinese editions of these decks, in TCGdex, have the same card under every number (2027-01-01); SVHK and SVHM don't, so they are left out
CHECKED |= {k: [(f"https://github.com/tcgdex/cards-database/tree/master/data-asia/{s}", n)] for k, s, n in (
    ("start-deck-100", "S/SI", "1-414"),
    ("sv-ex-start-decks", "SV/SVD", "1-139"),
    ("fuecoco-ampharos-ex-starter-set-ex", "SV/SVAL", "1-21"),
    ("mewtwo-ex-starter-set-terastal", "SV/SVEM", "1-20"),
    ("quaxly-mimikyu-ex-starter-set-ex", "SV/SVAW", "1-23"),
    ("ex-special-set", "SV/SVP1", "1-7"),
    ("skeledirge-ex-starter-set-terastal", "SV/SVEL", "1-20"),
    ("premium-trainer-box-ex", "SV/SVB", "1-28"),
    ("sword-shield-family-pokemon-card-game", "S/SH", "1-53"),
    ("sprigatito-lucario-ex-starter-set-ex", "SV/SVAM", "1-23"),
    ("zacian-zamazenta-vs-eternatus-special-deck-set", "S/SJ", "1-30"),
    ("ex-starter-set-pikachu-ex-pawmot", "SV/SVC", "1-21"),
    ("ruler-of-the-black-flame-deck-build-box", "SV/SVF", "1-38"),
    ("v-union-special-card-sets", "S/SP5", "1, 5, 9, 13"))}
# Bulbapedia's own lists for these decks, each read whole (2027-01-01)
CHECKED |= {k: [(BULBAPEDIA.format(p), n)] for k, p, n in (
    ("v-starter-decks", "V_Starter_Decks", "1-127"),
    ("gx-starter-decks", "GX_Starter_Decks", "1-131"),
    ("generations-start-decks", "Generations_Start_Decks", "1-169"),
    ("pokemon-e-starter-deck", "Pok%C3%A9mon-e_Starter_Deck", "1-29"),
    ("torchic-constructed-starter-deck", "Torchic_Constructed_Starter_Deck", "1-19"),
    ("salamence-constructed-starter-deck", "Salamence_Constructed_Starter_Deck", "1-19"),
    ("treecko-constructed-starter-deck", "Treecko_Constructed_Starter_Deck", "1-19"),
    ("mudkip-constructed-starter-deck", "Mudkip_Constructed_Starter_Deck", "1-19"),
    ("flygon-constructed-starter-deck", "Flygon_Constructed_Starter_Deck", "1-19"),
    ("metagross-constructed-starter-deck", "Metagross_Constructed_Starter_Deck", "1-19"),
    ("deoxys-constructed-starter-deck", "Deoxys_Constructed_Starter_Deck", "1-15"),
    ("rayquaza-constructed-starter-deck", "Rayquaza_Constructed_Starter_Deck", "1-15"),
    ("meganium-constructed-starter-deck", "Meganium_Constructed_Starter_Deck", "1-16"),
    ("typhlosion-constructed-starter-deck", "Typhlosion_Constructed_Starter_Deck", "1-16"),
    ("feraligatr-constructed-starter-deck", "Feraligatr_Constructed_Starter_Deck", "1-16"),
    ("mirage-s-mew-constructed-starter-deck", "Mirage%27s_Mew_Constructed_Starter_Deck", "1-16"),
    ("earth-s-groudon-ex-constructed-starter-deck", "Earth%27s_Groudon_ex_Constructed_Starter_Deck", "1-16"),
    ("ocean-s-kyogre-ex-constructed-starter-deck", "Ocean%27s_Kyogre_ex_Constructed_Starter_Deck", "1-16"),
    ("magma-deck-kit", "Magma_Deck_Kit", "1-33"),
    ("aqua-deck-kit", "Aqua_Deck_Kit", "1-33"),
    ("gift-box-latias", "Gift_Box", "1-18"),
    ("gift-box-latios", "Gift_Box", "1-18"),
    ("black-deck-kit", "Black_Deck_Kit", "1-20"),
    ("silver-deck-kit", "Silver_Deck_Kit", "1-20"),
    ("emerald-gift-box-deoxys", "Gift_Box_Emerald", "1-19"),
    ("emerald-gift-box-rayquaza", "Gift_Box_Emerald", "1-19"),
    ("grass-quick-construction-pack", "Quick_Construction_Packs", "1-15"),
    ("fire-quick-construction-pack", "Quick_Construction_Packs", "1-15"),
    ("water-quick-construction-pack", "Quick_Construction_Packs", "1-15"),
    ("lightning-quick-construction-pack", "Quick_Construction_Packs", "1-15"),
    ("psychic-quick-construction-pack", "Quick_Construction_Packs", "1-15"),
    ("fighting-quick-construction-pack", "Quick_Construction_Packs", "1-15"),
    ("mew-lucario-gift-box-mew", "Gift_Box_Mew_%E2%80%A2_Lucario", "1-15"),
    ("mew-lucario-gift-box-lucario", "Gift_Box_Mew_%E2%80%A2_Lucario", "1-15"),
    ("mew-lucario-gift-box-crawdaunt", "Gift_Box_Mew_%E2%80%A2_Lucario", "1-15"),
    ("mew-lucario-gift-box-mightyena", "Gift_Box_Mew_%E2%80%A2_Lucario", "1-15"),
    ("mew-lucario-gift-box-pokemon", "Gift_Box_Mew_%E2%80%A2_Lucario", "1-2"),
    ("imprison-gardevoir-ex-constructed-standard-deck", "Imprison!_Gardevoir_ex_Constructed_Standard_Deck", "1-24"),
    ("extra-regulation-box", "Extra_Regulation_Box", "1-48"),
    ("m-master-deck-build-box-power-style", "M_Master_Deck_Build_Box_Power_Style", "1-49"),
    ("intro-pack-bulbasaur", "Intro_Pack", "1-40"),
    ("intro-pack-squirtle", "Intro_Pack", "1-40"),
    ("everyone-s-exciting-battle", "Everyone%27s_Exciting_Battle", "1-47"),
    ("team-plasma-battle-gift-set", "Team_Plasma_Battle_Gift_Set", "1-16"),
    ("beginning-set-black-white", "Beginning_Set", "1-37"),
    ("beginning-set-black-white-2", "Beginning_Set", "1-34"),
    ("beginning-set-pikachu", "Beginning_Set", "1-34"),
    ("national-beginning-set", "National_Beginning_Set", "1-34"),
    ("dpt-entry-pack-giratina", "Entry_Pack_DPt", "1-13"),
    ("dpt-entry-pack-dialga", "Entry_Pack_DPt", "1-13"),
    ("dpt-entry-pack-palkia", "Entry_Pack_DPt", "1-13"),
    ("virizion-battle-strength-deck", "Cobalion_Battle_Strength_Deck", "1-14"),
    ("terrakion-battle-strength-deck", "Cobalion_Battle_Strength_Deck", "1-14"),
    ("cobalion-battle-strength-deck", "Cobalion_Battle_Strength_Deck", "1-14"),
    ("keldeo-battle-strength-deck", "Keldeo_Battle_Strength_Deck", "1-15"),
    ("battle-theme-deck-victini", "Battle_Theme_Deck:_Victini", "1-21"),
    ("zekrom-ex-battle-strength-deck", "Zekrom-EX_Battle_Strength_Deck", "1-18"),
    ("reshiram-ex-battle-strength-deck", "Reshiram-EX_Battle_Strength_Deck", "1-18"),
    ("white-kyurem-ex-battle-strength-deck", "White_Kyurem-EX_Battle_Strength_Deck", "1-18"),
    ("journey-partners", "Journey_Partners", "1-9"),
    ("xy-beginning-set", "XY_Beginning_Set", "1-39"),
    ("xerneas-half-deck", "Xerneas_Half_Deck", "1-14"),
    ("yveltal-half-deck", "Yveltal_Half_Deck", "1-14"),
    ("flareon-gx-vaporeon-gx-jolteon-gx-starter-sets", "Eevee-GX_Starter_Sets", "1-38"),
    ("trainer-battle-decks", "Trainer_Battle_Decks", "1-31"),
    ("tag-team-gx-starter-sets", "TAG_TEAM_GX_Starter_Sets", "1-31"),
    ("premium-trainer-box", "Premium_Trainer_Box", "1-18"),
    ("ultra-sun-ultra-moon-deck-build-boxes", "Ultra_Sun_%26_Ultra_Moon_Deck_Build_Boxes", "1-41"),
    ("ultra-sun-ultra-moon-premium-trainer-box", "Ultra_Sun_%26_Ultra_Moon_Premium_Trainer_Box", "1-20"),
    ("decidueye-gx-incineroar-gx-primarina-gx-starter-sets", "Sun_%26_Moon_Starter_Set", "1-59"),
    ("venusaur-starter-set-vmax", "Venusaur_%26_Blastoise_VMAX_Starter_Sets", "1-21"),
    ("blastoise-vmax-starter-set", "Venusaur_%26_Blastoise_VMAX_Starter_Sets", "1-20"),
    ("ash-vs-team-rocket-battle-set", "Ash_vs_Team_Rocket_Deck_Kit", "1-26"),
    ("solgaleo-gx-lunala-gx-legendary-starter-set", "Solgaleo-GX_%26_Lunala-GX_Legendary_Starter_Set", "1-21"),
    ("rockruff-full-power-deck", "Rockruff_Full_Power_Deck", "1-13"),
    ("raichu-break-evolution-pack", "Raichu_BREAK_Evolution_Pack", "1-10"),
    ("super-legend-set-xerneas-ex-yveltal-ex", "Super_Legend_Set:_Xerneas-EX_%26_Yveltal-EX", "1-23"),
    ("emboar-ex-vs-togekiss-ex-battle-starter-set", "Emboar-EX_vs_Togekiss-EX_Deck_Kit", "1-22"),
    ("giratina-vs-dialga-deck-kit-giratina", "Giratina_vs_Dialga_Deck_Kit", "1-14"),
    ("giratina-vs-dialga-deck-kit-dialga", "Giratina_vs_Dialga_Deck_Kit", "1-14"),
    ("leafeon-vs-metagross-expert-deck-leafeon", "Leafeon_vs_Metagross_Expert_Deck", "1-15"),
    ("leafeon-vs-metagross-expert-deck-metagross", "Leafeon_vs_Metagross_Expert_Deck", "1-14"),
    ("infernape-vs-gallade-sp-deck-kit-infernape", "Infernape_vs_Gallade_SP_Deck_Kit", "1-18"),
    ("infernape-vs-gallade-sp-deck-kit-gallade", "Infernape_vs_Gallade_SP_Deck_Kit", "1-18"),
    ("garchomp-vs-charizard-sp-deck-kit-garchomp", "Garchomp_vs_Charizard_SP_Deck_Kit", "1-16"),
    ("garchomp-vs-charizard-sp-deck-kit-charizard", "Garchomp_vs_Charizard_SP_Deck_Kit", "1-16"),
    ("dpt-gift-box-chimchar", "Gift_Box_DPt", "1-13"),
    ("dpt-gift-box-turtwig", "Gift_Box_DPt", "1-14"),
    ("dpt-gift-box-piplup", "Gift_Box_DPt", "1-15"),
    ("dpt-gift-box-pikachu", "Gift_Box_DPt", "1-15"),
    ("holon-research-tower-fire-quarter-deck", "Holon_Research_Tower_Fire_Quarter_Deck", "1-15"),
    ("holon-research-tower-water-quarter-deck", "Holon_Research_Tower_Water_Quarter_Deck", "1-15"),
    ("holon-research-tower-lightning-quarter-deck", "Holon_Research_Tower_Lightning_Quarter_Deck", "1-15"),
    ("pokemon-tcg-classic-venusaur", "Pok%C3%A9mon_Trading_Card_Game_Classic", "1-32"),
    ("pokemon-tcg-classic-charizard", "Pok%C3%A9mon_Trading_Card_Game_Classic", "1-32"),
    ("pokemon-tcg-classic-blastoise", "Pok%C3%A9mon_Trading_Card_Game_Classic", "1-32"),
    ("25th-anniversary-golden-box", "25th_Anniversary_Golden_Box", "1-15"),
    ("intro-pack-neo-chikorita", "Intro_Pack_Neo", "1-30"),
    ("intro-pack-neo-totodile", "Intro_Pack_Neo", "1-30"),
    ("shaymin-lv-x-collection-pack", "Collection_Packs", "1-12"),
    ("mewtwo-lv-x-collection-pack", "Collection_Packs", "1-12"),
    ("regigigas-lv-x-collection-pack", "Collection_Packs", "1-12"),
    ("battle-starter-deck-torterra", "Battle_Starter_Decks", "1-10"),
    ("battle-starter-deck-magmortar", "Battle_Starter_Decks", "1-9"),
    ("battle-starter-deck-blastoise", "Battle_Starter_Decks", "1-10"),
    ("battle-starter-deck-raichu", "Battle_Starter_Decks", "1-11"),
    ("pokemon-card-game-battle-academy", "Pok%C3%A9mon_Card_Game_Battle_Academy", "1-66"),
    ("battle-partners-deck-build-box", "Battle_Partners_Deck_Build_Box", "1-45"),
    ("premium-trainer-box-mega", "Premium_Trainer_Box_MEGA", "1-43"))}
CHECKED |= {"fire-starter-set-v": [(POKEWIKI.format("Starter_Set_V_Hon%C5%8D"), "1-23")], "grass-starter-set-v": [(POKEWIKI.format("Starter_Set_V_Kusa"), "1-23")], "grimmsnarl-vmax-starter-set": [(POKEWIKI.format("Starter_Set_VMAX_Ohlonge"), "1-20")]}
CHECKED |= {k: [(BULBAPEDIA.format(p), n)] for k, p, n in (
    ("cerulean-city-gym-deck", "Hanada_City_Gym", "all"),
    ("pewter-city-gym-deck", "Nivi_City_Gym", "all"),
    ("celadon-city-gym-deck", "Tamamushi_City_Gym", "all"),
    ("vermilion-city-gym-deck", "Kuchiba_City_Gym", "all"),
    ("cinnabar-city-gym-deck", "Guren_Town_Gym", "all"),
    ("saffron-city-gym-deck", "Yamabuki_City_Gym", "all"),
    ("shockwave-tyranitar-ex-constructed-standard-deck", "Shockwave!_Tyranitar_ex_Constructed_Standard_Deck", "1-24"),
    ("arceus-lv-x-deck-grass-fire", "Arceus_LV.X_Deck:_Grass_%26_Fire", "1-17"),
    ("arceus-lv-x-deck-lightning-psychic", "Arceus_LV.X_Deck:_Lightning_%26_Psychic", "1-17"),
    ("steelix-constructed-standard-deck", "Steelix_Constructed_Standard_Deck", "1-19"),
    ("tyranitar-constructed-standard-deck", "Tyranitar_Constructed_Standard_Deck", "1-19"),
    ("master-deck-build-box-ex", "Master_Deck_Build_Box_EX", "1-46"),
    ("blastoise-kyurem-ex-combo-deck", "Blastoise_+_Kyurem-EX_Combo_Deck", "1-18"),
    ("mewtwo-vs-genesect-deck-kit-genesect", "Mewtwo_vs_Genesect_Deck_Kit", "1-16"),
    ("mewtwo-vs-genesect-deck-kit-mewtwo", "Mewtwo_vs_Genesect_Deck_Kit", "1-16"),
    ("fire-lightning-battle-strength-set", "Fire/Lightning_Battle_Strength_Set", "all"),
    ("grass-fighting-battle-strength-set", "Grass/Fighting_Battle_Strength_Set", "all"),
    ("water-psychic-battle-strength-set", "Water/Psychic_Battle_Strength_Set", "all"),
    ("sun-moon-family-pokemon-card-game", "Sun_%26_Moon_Family_Pok%C3%A9mon_Card_Game", "1-51"),
    ("great-detective-pikachu", "Detective_Pikachu", "1-25"),
    ("fighting-starter-set-v", "V_Starter_Sets", "1-24"),
    ("lightning-starter-set-v", "V_Starter_Sets", "1-24"),
    ("water-starter-set-v", "V_Starter_Sets", "1-23"),
    ("vmax-special-set", "VMAX_Special_Set", "1-4"),
    ("single-strike-rapid-strike-premium-trainer-boxes", "Single_Strike_%26_Rapid_Strike_Premium_Trainer_Boxes", "1-33"),
    ("silver-lance-jet-black-spirit-jumbo-pack-set", "Silver_Lance_%26_Jet-Black_Spirit_Jumbo_Pack_Set", "1-6"),
    ("eevee-heroes-vmax-special-set", "Eevee_Heroes_VMAX_Special_Set", "1-4"),
    ("charizard-vstar-vs-rayquaza-vmax-special-deck-set", "Charizard_VSTAR_vs_Rayquaza_VMAX_Special_Deck_Set", "1-30"),
    ("svg-special-deck-set", "Venusaur_%26_Charizard_%26_Blastoise_Special_Deck_Set_ex", "1-52"),
    ("ancient-koraidon-ex-starter-deck-build-set", "Starter_Deck_%26_Build_Sets", "1-53"),
    ("future-miraidon-ex-starter-deck-build-set", "Starter_Deck_%26_Build_Sets", "1-53"),
    ("chien-pao-ex-battle-master-deck", "Battle_Master_Decks", "1-19"),
    ("terastal-charizard-ex-battle-master-deck", "Battle_Master_Decks", "1-21"),
    ("ex-starter-set-steven-s-beldum-metagross-ex", "Ex_Starter_Set_Steven's_Beldum_%26_Metagross_ex", "1-19"),
    ("start-deck-100-battle-collection-corociao-version", "Start_Deck_100_Battle_Collection_CoroCiao_Version", "1-23"),
    ("eevee-ex-starter-set-ex", "Ex_Starter_Sets_2026", "1-20"),
    ("sprigatito-meowscarada-ex-starter-set-ex", "Ex_Starter_Sets_2026", "1-18"),
    ("zorua-zoroark-ex-starter-set-ex", "Ex_Starter_Sets_2026", "1-20"),
)}
CHECKED |= {k: [(POKEWIKI.format(p), n)] for k, p, n in (
    ("tag-team-gx-deck-build-box", "Deck_Build_BOX_TAG_TEAM_GX", "1-29"),
    ("sword-shield-premium-trainer-box", "Premium_Trainer_Box_Sword_%26_Shield", "1-24"),
    ("zacian-zamazenta-box", "Zacian_%2B_Zamazenta_BOX", "1-7"),
    ("charizard-vmax-starter-set", "Starter_Set_VMAX_Lizardon", "1-21"),
    ("charizard-vmax-starter-set-december-2020", "Starter_Set_VMAX_Lizardon", "1-21"),
    ("gengar-vmax-high-class-deck", "High-Class_Deck_Gangar_VMAX", "1-20"),
    ("inteleon-vmax-high-class-deck", "High-Class_Deck_Intereon_VMAX", "1-23"),
    ("25th-anniversary-creatures-deck", "Creatures_Deck", "all"),
    ("mega-diancie-ex-starter-set-mega", "Starter_Set_MEGA_Mega_Diancie_ex", "1-22"),
    ("noivern-break-evolution-pack", "BREAK_Shinka_Pack_Onvern_BREAK", "1-10"),
    ("m-master-deck-build-box-speed-style", "M-Master_Deck_Build_Box_Speed_Style", "1-49"),
    ("tag-team-gx-premium-trainer-box", "Premium_Trainer_Box_TAG_TEAM_GX", "1-35"),
    ("marnie-s-morpeko-grimmsnarl-ex-starter-set-ex", "Starter_Set_ex_Mary_no_Morpeko_%26_Ohlonge_ex", "1-20"),
    ("special-deck-set-mega", "Special_Deck_Set_MEGA_Mega_Ordile_%E2%80%A2_Mega_Kairyu_%E2%80%A2_Mega_Gangar", "1-38"),
)}
# English sets that tcg.txt lacks, in the order they appear. Most are reprints that keep the number of the card they copy, so each says what sets it apart.
# The World Championships decks and whose signature is printed on the cards. The names come from tcg.txt (2004 to 2011) and the decks' pages on Bulbapedia, read on 1 January 2027; the page of one deck couldn't be read.
WORLDS = """2004: blaziken-tech = Chris Fulop, magma-spirit = Tsuguyoshi Yamato, rocky-beach = Reed Weichler, team-rushdown = Kevin Nguyen
            2005: bright-aura = Curran Hill, dark-tyranitar = Takashi Yoneda, king-of-the-west = Michael Gonzalez, queendom = Jeremy Maron
            2006: b-l-s = Hiroki Yano, eeveelutions = Jimmy Ballard, mewtrick = Jason Klaczynski, suns-moons = Miska Saari
            2007: flyvees = Jun Hasebe, legendary-ascent = Tom Roos, rambolt = Jeremy Scharff-Kim, swift-empoleon = Akira Miyazaki
            2008: bliss-control = Paul Atanassov, empotech = Dylan Lefavour, intimidation = Tristan Robinson, psychic-lock = Jason Klaczynski
            2009: crowned-tiger = Tsubasa Nakamura, luxdrill = Stephen Silvestro, queengar = Jason Martinez, stallgon = David Cohen
            2010: boltevoir = Michael Pramawat, happy-luck = Mychael Bryan, luxchomp-of-the-spirit = Yuta Komatsuda, power-cottonweed = Yuka Furusawa
            2011: megazone = Gustavo Wada, reshiphlosion = Christopher Kan, the-truth = Ross Cawthon, twinboar = David Cohen
            2012: terraki-mewtwo = Shuto Itagaki, pesadelo-prism = Igor Costa, eeltwo = Chase Moloney, cmt = Zachary Bokhari
            2013: american-gothic = Ian Whiton, darkrai = Jason Klaczynski, anguille-sous-roche = Clément Lamberton, ultimate-team-plasma = Yugo Sato
            2014: plasma-power = Haruto Kobayashi, trevgor = Trent Orndorff, emerald-king = Andrew Estrada, crazy-punch = Michikazu Tsuda
            2015: primal-groudon = Alejandro Ng-Guzman, the-flying-hammer = Rowan Stavenow, punches-n-bites = Patrick Martinez, honorstoise = Jacob Van Wagner
            2016: bebe-deck = Jesper Eriksen, magical-symphony = Shintaro Ito, black-dragon = Shunto Sadahiro, ninja-blitz = Cody Walinski
            2017: infinite-force = Diego Cassiraga, golisodor = Naoto Suzuki, samurai-sniper = Kabu Fukase, ice-path-ftw
            2018: victory-map = Robin Schulz, dragones-y-sombras = Pedro Eugenio Torres, garbanette = Magnus Pedersen, buzzroc = Naohito Inoue
            2019: mind-blown = Shintaro Ito, perfection = Henry Brand, fire-box = Kaya Lichtleitner, pikarom-judge = Haruki Miyamoto
            2022: ice-rider-palkia = Rikuto Ohashi, cheryl-again = Sebastian Lashmet, the-shape-of-mew = André Chiasson, adp = Ondřej Škubal
            2023: mew-s-revenge = Vance Kelley, colorless-lugia = Gabriel Fernandez, lost-box-kyogre = Shao Tong Yen, psychic-elegance = Tord Reklev
            2024: ancient-toolbox = Sakuya Ota, crushing-thorn = Fernando Cifuentes, the-don = Jesse Parker, regidrago-vstar = Evan Pavelski
            2025: flutter-devo-gardevoir = Riley McKay, joltdengo = Liao Fu Guan, jp-raging-bolt = Yuya Okita, pult-bomb = Jose Cruz Galindo-Resendiz"""
WORLDS = {f"{l[:4]}-world-championships-deck-{d}": who.strip() for l in map(str.strip, WORLDS.splitlines()) for d, _, who in (x.strip().partition(" =") for x in l[5:].split(","))}
ENGLISH = """miscellaneous-promos sample-set trainer-deck-a trainer-deck-b vs-tropical-mega-battle energize-your-game e-card-box-toppers ex-battle-stadium pikachu-world-collection-2000 pikachu-world-collection
        first-partner-collector-s-binder first-partner-pack battle-academy-2020 battle-academy-2022 battle-academy-2024 sm-trainer-kit-alolan-ninetales sm-trainer-kit-alolan-sandslash
        pokemon-tcg-classic-blastoise pokemon-tcg-classic-charizard pokemon-tcg-classic-venusaur holiday-calendar-2022 holiday-calendar-2023 holiday-calendar-2024 holiday-calendar-2025
        2022-trick-or-trade-booster-bundle 2023-trick-or-trade-booster-bundle 2024-trick-or-trade-booster-bundle gym-series-one gym-series-two gym-series-three
        2005-energies 2006-energies 2007-energies 2009-energies 2010-energies 2011-energies 2013-energies 2017-energies 2019-energies 2020-energies 2022-energies""".split()
PRIZES = ["play-pokemon-prize-pack-series-" + x for x in "one two three four five six seven eight nine".split()]
# Single cards missing from English sets in tcg.txt: its name for the set -> our set name, and its ids for the cards.
MISSING_EN = {"wizards-black-star-promos": ("Wizards Black Star Promos", "56"), "bw-black-star-promos": ("BW Black Star Promos", "bw004 bw005"), "celebrations": ("Celebrations", "58"),
              "sv-black-star-promos": ("SVP Black Star Promos", "no-500"), "me-black-star-promos": ("MEP Black Star Promos", "131 no-500"), "team-up": ("Team Up", "darkness- fairy- fighting- fire- grass- lightning- metal- psychic- water-")}
# What tcg.txt calls the same stamp.
STAMPS = {"play-pokemon-stamp": {"player-rewards-program"}, "pikachu-jack-o-lantern-stamp": {"trick-or-trade"}, "snowflake-stamp": {"snowflake"}, "gym-stamp": {"gym-challenge"}, "pikachu-tail-stamp": {"pikachu-tail"}, "jumbo-25th-anniversary-stamp": {"25th-celebration"}}
TONGUE = {"de": "German", "es": "Spanish", "fr": "French", "it": "Italian", "ja": "Japanese", "ko": "Korean", "nl": "Dutch", "pl": "Polish", "pt": "Portuguese", "zh-Hant": "Chinese"}

LANGUAGE = re.compile(r"^An? (?!Japanese)(\w+)-language")
VERSION = (re.compile(r"[Tt]his is the (boy|girl)'s"), re.compile(r"design(?:, by [^,]+,)? won in (?:Shogakukan's )?(.+?)(?:\s\(|,|\.)"), re.compile(r"card of the magazine (.+?) \("))
REGION = re.compile(r"^The (\S+(?: and \S+)?) (?:card|version) of")
GROUP = re.compile(r"\b(Secret Super Battle|Tropical Mega Battle|(?:junior|senior|masters|open|elementary)(?:[ -]school)? (?:division|league|class))\b", re.I)


# Second lists for the English sets (1 and 2 January 2027). For the decks of 2011 and later only the names were compared; three decks' pages couldn't be read. Those of 2004 to 2010 agree with the signed cards in TCGdex.
CHECKED |= {k: [("https://github.com/tcgdex/cards-database/pull/2419", "all")] for k in PRIZES}
CHECKED |= {k: [(BULBAPEDIA.format(p), "all")] for k, p in (*((f"{y}-trick-or-trade-booster-bundle", f"Trick_or_Trade_{y}") for y in (2022, 2023, 2024)), *((f"battle-academy-{y}", f"Battle_Academy_{y}") for y in (2020, 2022, 2024)))}
PAGES = {"cmt": "CMT_Deck", "darkrai": "Darkrai_Deck", "the-don": "The_%27Don", "mew-s-revenge": "Mew%27s_Revenge", "punches-n-bites": "Punches_%27N%27_Bites", "honorstoise": "Honorstoise"}
CHECKED |= {f"english/pokemon-tcg-classic-{k}": [(BULBAPEDIA.format("Pok%C3%A9mon_Trading_Card_Game_Classic"), "all")] for k in ("blastoise", "charizard", "venusaur")}
CHECKED |= {k: [(BULBAPEDIA.format(PAGES.get(d := k.partition("deck-")[2], "@")), "names")] for k in WORLDS if k[:4] > "2010" and not k.endswith(("ice-path-ftw", "pikarom-judge", "psychic-elegance"))}


def plain(name: str) -> str:
    """A name without its accents, marks and spaces, to compare two lists."""
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", name.lower().replace("δ", "delta")).encode("ascii", "ignore").decode())


def listed(path: Path) -> dict[tuple[str, str, str], set[str]]:
    """What tcg.txt already has: number, cards in the set and name -> the versions."""
    out: dict[tuple[str, str, str], set[str]] = {}; on = False; count = ""
    for l in path.read_text(encoding="utf-8").splitlines():
        if l[:1] == "@": lang, _, _, _, count, _ = l[2:].split(" | "); on = lang == "en"
        elif on and l and l[0] != "#":
            num, name, _, codes = (x.strip() for x in l.split("|")); out.setdefault((num.lstrip("0"), count, plain(name)), set()).update(codes.split(", "))
    return out


def sheen(code: str) -> str:
    """The finish in a version's name, in either list."""
    return "cosmos" if "cosmos" in code else "reverse" if "reverse" in code else "none" if "non-holo" in code or code.startswith("normal") else "holo" if "holo" in code else ""


# Cards whose picture came out in neither English nor Japanese (2 January 2027): set -> the cards, and second lists that say the same. Two things made a card clear: the dataset links its picture to no
# English or Japanese card, or has none of that name by that artist, and Bulbapedia names the card or its picture as made for those markets. Where nothing is listed here, only the dataset says so.
# Garchomp ex and Meowscarada ex are linked there to another picture by mistake: Bulbapedia, and the artist the dataset itself gives, tell them apart.
ONLY_CHINA, ALONE = BULBAPEDIA.format("Category:Cards_with_Simplified_Chinese-exclusive_artwork"), {"korean/ex-special-set-ver-2/003": "PLANETA Yamashita"}
ABROAD = {f"zh-hans/{k}": (ids, [(ONLY_CHINA, "names")]) for k, ids in {
    "gem-pack-volume-1": "0109 0309 0509 0701 0702 0703 0704 0705 0707 0709", "gem-pack-volume-2": "0115 0615 0715 0915", "gem-pack-volume-3": "0207 0307 0407 1107 1507", "gem-pack-volume-4": "0107", "gem-pack-volume-6": "1907", "gem-pack-volume-7": "0307",
    "brave-stars-charm": "001 002 003 064 065 092 093", "brave-stars-courage": "001 002 003 004 039 040 112", "shadow-of-glory": "008 012 013 014 015", "victory-star-guide": "015", "shadow-of-the-blue-sea-roar": "057",
    "primordial-arts-overgrow": "130 161", "primordial-arts-torrent": "129 160", "battle-party-dream-together": "014 044", "battle-party-shining-dream": "001 002 003 023 024 025", "master-strategy-deck-building-set-miraidon-ex": "003",
    "collect-151": "170 171 172 173", "bonus-round": "158 159 162", "fearless-terastal": "155", "dark-crystal-blaze": "157 164", "true-mystery": "152 163", "blade-awakening": "245", "brilliant-illusions": "255", "chasing-glory": "276",
    "black-bolt": "173", "white-flare": "173", "radiant-energy-vol-2": "023"}.items()}
ABROAD |= {k: (ids, [(BULBAPEDIA.format(p), n) for p, n in seconds]) for k, ids, *seconds in (
    ("zh-hans/gem-pack-volume-5", "0101 0102 0103 0104 0105 0106 0107 2207 2307 2407", ("Category:Cards_with_Simplified_Chinese-exclusive_artwork", "names 2207-2407")),
    ("zh-hans/battle-party-dream-together-reward-pack", "015 017", ("Category:Cards_with_Simplified_Chinese-exclusive_artwork", "names 15")),
    ("zh-hans/stellar-crystal", "257", ("Lisia%27s_Appeal_(Surging_Sparks_179)", "names")),
    ("zh-hans/terastal-gathering", "045 234", ("Garchomp_ex_(Paradox_Rift_38)", "names 45"), ("Category:Cards_with_Simplified_Chinese-exclusive_artwork", "names 234")),
    ("zh-hans/sv-chinese-promos", "003 011 038 113 114", ("SV-P_Promotional_cards_(SCTCG)", "all")),
    ("zh-hant/scarlet-violet-promos", "051 052 057 153", ("SV-P_Promotional_cards_(TCTCG)", "51-57"), ("Pikachu_(Temporal_Forces_51)", "names 153")),
    ("korean/scarlet-violet-promos", "052 053 173", ("SV-P_Promotional_cards_(KTCG)", "52-53"), ("Ditto_(SV-P_Promo_173)", "173")),
    ("thai/scarlet-violet-promos", "057 058", ("SV-P_Promotional_cards_(TTCG)", "all")),
    ("indonesian/scarlet-violet-promos", "077 078 101 154 155 190 191", ("SV-P_Promotional_cards_(ITCG)", "77-101"), ("Pikachu_in_a_Batik_Shirt_(SV-P_Promo_101)", "101-191")),
    ("korean/mega-evolution-promos", "040", ("Magikarp_(M-P_Promo_40)", "all")),
    ("thai/mega-evolution-promos", "148", ("Lisia%27s_Appeal_(Surging_Sparks_179)", "names")), ("indonesian/mega-evolution-promos", "172", ("Lisia%27s_Appeal_(Surging_Sparks_179)", "names")),
    ("korean/sun-moon-promos", "001 126", ("SM-P_Promos_(KTCG)", "all"), ("Pikachu_(SM-P_Promo_1)", "1"), ("Zeraora_(Team_Up_52)", "names 126")),
    ("thai/sun-moon-promos", "004", ("Pikachu_(SM-P_Promo_1)", "all")), ("indonesian/sun-moon-promos", "009", ("Pikachu_(SM-P_Promo_1)", "all")),
    ("korean/ex-special-set-ver-2", "003 006 009", ("Meowscarada_ex_(Paldea_Evolved_15)", "names 3")),
    *((f"{l}/tactical-deck-{d}-ex", n, (p, "names")) for l in ("zh-hant", "thai", "indonesian") for d, n, p in (("gardevoir", "004", "Tactics_Decks_(ATCG)"), ("miraidon", "008", "Tactics_Decks_(ATCG)"), ("meowscarada", "005", "Meowscarada_ex_(Paldea_Evolved_15)"), ("terastal-garchomp", "001", "Garchomp_ex_(Paradox_Rift_38)"))))}


def abroad(folder: Path) -> list[str]:
    """Cards of other languages whose picture came out in neither English nor Japanese. ABROAD names them one by one, and a card the dataset no longer has is an error."""
    out = []
    for name, (ids, seconds) in ABROAD.items():
        d = json.loads((folder / f"v1/sets/{name}.json").read_text(encoding="utf-8")); cards = {c["id"]: c for c in d["cards"]}
        out += [f"@ {name.partition('/')[2]} | {d['englishName']}, {TONGUES[name.partition('/')[0]]} ({d['code']}) | {name}", *(f"& {u} | {n}" for u, n in seconds)]
        if tell := (d.get("tell") or {}).get("text"): out.append(f"? {tell}.")
        for cid in ids.split():
            c = cards[cid]; title = c["englishName"]; text = (c.get("description") or {}).get("text", ""); artist = ALONE.get(f"{name}/{cid}") or c.get("credit")
            for v in sorted(c["variants"], key=lambda v: v["id"] != c.get("defaultVariant")):
                says = f"{f'Picture by {artist}, made' if artist else 'A picture made'} for cards outside Japan and not known from an English or Japanese card. {first(text)}".strip()
                out.append(" | ".join(x.replace("|", "/") for x in (c["id"] + ("" if v["id"] == c.get("defaultVariant") else "+" + v["id"]), c["number"]["printed"], c["name"] if c["name"] != title else "", title, ",".join(str(s["id"]) for s in c.get("species") or []),
                                                                       c["released"]["date"][:4], v["id"], "", "", says)).rstrip(" |"))
        out.append("")
    return out


def english(folder: Path, tcg: Path) -> list[str]:
    """The English sets. A version that tcg.txt already lists under the card it copies isn't listed again, and a stamped card that came in two series of Prize Packs is listed once."""
    have, packs, out = listed(tcg), {}, []; only = {k: v[1].split() for k, v in MISSING_EN.items()}
    for name in [*WORLDS, *ENGLISH, *PRIZES, *MISSING_EN]:
        d = json.loads((folder / f"v1/sets/english/{name}.json").read_text(encoding="utf-8")); label = d["name"]; rows = []; skipped = 0; who = WORLDS.get(name)
        tell = (d.get("tell") or {}).get("text", "")
        for c in d["cards"]:
            if c["id"] == "ancient-mew": continue        # in tcg.txt already
            if name in only and not any(c["id"].startswith(x) if x.endswith("-") else c["id"] == x for x in only[name]): continue
            no = (c.get("number") or {}).get("printed") or ""; no = "" if no.startswith("No. ") else no; a, _, b = no.partition("/"); title = c["name"]; text = (c.get("description") or {}).get("text", "")
            groups: dict[str, list[dict]] = {}; order: dict[str, list[int]] = {}        # the cards of a teaching deck are numbered in their order of play: one entry, which gives the numbers
            for v in sorted(c["variants"], key=lambda v: v["id"] != c.get("defaultVariant")):
                m = re.match(r"(.*)-(\d+)-((?:silhouette|circle)-stamp)$", v["id"]); k = f"{m[1]}-{m[3]}" if m else v["id"]; groups.setdefault(k, []).append(v)
                if m: order.setdefault(k, []).append(int(m[2]))
            marks = {w for s, ws in STAMPS.items() if any(k.endswith(s) for k in groups) for w in ws} | ({plain(who)} if who else set())
            same = [x for (n, count, t), codes in have.items() if (who or no) and t == plain(title) and (not no or n == a.lstrip("0") and (not b or count == b.lstrip("0"))) for x in sorted(codes) if any(w in marks or plain(w) in marks for w in re.findall(r"stamp:([\w-]+)", x)) and (name != "first-partner-pack" or "jumbo" in x)]
            gone = set()
            for exact in (True, False):        # the same finish first; what is left over is the same card, and the lists only disagree on its finish
                for k in groups:
                    x = next((x for x in same if not exact or sheen(x) == sheen(k)), None) if k not in gone else None
                    if x: same.remove(x); gone.add(k)
            skipped += len(gone); default = next(iter(groups))
            for k, vs in groups.items():
                if k in gone: continue
                where = [x["name"] for x in vs[0].get("distributions") or []]
                if name in PRIZES:
                    where = [label]; key = (a, b, plain(title), k)
                    if key in packs: packs[key][7] += "; " + label; continue
                rows.append([c["id"] + ("" if k == default else "+" + k), no, "", title, ",".join(str(s["id"]) for s in c.get("species") or []), c["released"]["date"][:4], k, "; ".join(where),
                             f"{who}'s signature" if who else "player's signature" if name in WORLDS else "", "" if no or where else first(text), TONGUE.get(c.get("language"), ""), "", ", ".join(map(str, sorted(order.get(k, []))))])
                if name in PRIZES: packs[key] = rows[-1]
        if not rows: continue
        head = [f"@ {name} | {MISSING_EN[name][0] if name in only else label} | english/{name}", *(f"& {u.replace('@', re.sub('.*: ', '', label).replace(' ', '_'))} | {n}" for u, n in CHECKED.get(f"english/{name}") or CHECKED.get(name, []))]
        if name in WORLDS: head.append("= border | gray")
        if tell and name not in only: head.append(f"? {tell}.")
        if skipped: head.append(f"? {skipped} more card{'s' * (skipped > 1)} of this set {'are' if skipped > 1 else 'is'} listed with the same stamp or signature under the set{'s' * (skipped > 1)} {'they copy' if skipped > 1 else 'it copies'}.")
        out.append((head, rows))
    return [x for head, rows in out for x in [*head, *(" | ".join(x.replace("|", "/") for x in r).rstrip(" |") for r in rows), ""]]


def first(text: str) -> str:
    """The first sentence. A full stop after an abbreviation or a number doesn't end it."""
    return re.split(r"(?<=[^.\s]{3}[.!?])\s+(?=[A-Z])", text.strip().replace("\n", " "))[0].replace("|", "/")


def lines(folder: Path, name: str, sid: str, label: str | None, have: set[str], only: str = "") -> list[str]:
    d = json.loads((folder / f"v1/sets/japanese/{name}.json").read_text(encoding="utf-8")); en, ja = d["englishName"], d["name"]
    if name in DECKS and d.get("code"): label = f"{en} ({d['code']})"
    label = label or (f"{en} ({sid})" if sid != name else f"{en} ({ja})" if re.search("[ぁ-ヿ一-鿿]", ja) else en)
    out = [f"@ {sid} | {label} | {name}", *(f"& {u} | {n}" for u, n in CHECKED.get(sid, []))]; rows, who = [], []
    for c in d["cards"]:
        if only and not (c["id"] > only[:-1] if only.endswith("-") else c["id"] in only.split()): continue
        no = (c.get("number") or {}).get("printed") or ""; text = (c.get("description") or {}).get("text", "")
        dexno = no.startswith("No. ") and int(no[4:]) in [s["id"] for s in c.get("species") or []]
        if no.startswith("No. ") or not re.search(r"\d|^[A-Z]{3}$", no): no = ""          # a Pokédex number, or a place in the list
        if no and re.sub(r"\D.*", "", no).lstrip("0") in have: continue
        title = re.sub(r"^.*\[(.+)\]$", r"\1", c["englishName"]) if re.match("[ぁ-ヿ一-鿿]", c["englishName"]) else c["englishName"]
        for v in sorted(c["variants"], key=lambda v: v["id"] != c.get("defaultVariant")):
            if (name, c["id"], v["id"]) in HAVE or "champions-league-2027" in v["id"]: continue      # that season is still being played, so not all of its copies exist yet
            code = v["id"]
            if name in DECKS and v.get("printRun") == "unlimited" and "unlimited" not in code and any(x.get("edition") == "first_edition" for x in c["variants"]): code = "unlimited-" + code      # the card's other printing says 1st edition
            stamped = re.search(r"-(20\d\d)-", v["id"]); year = c["released"]["date"][:4]
            where = [x["name"] for x in v.get("distributions") or []]; extra = [m[1] for m in (REGION.match(text), GROUP.search(first(text)), *(x.search(text) for x in VERSION)) if m and not no]
            extra = [{"boy": "boy's version", "girl": "girl's version"}.get(x, x) for x in extra]
            rows.append([c["id"] + ("" if v["id"] == c.get("defaultVariant") else "+" + v["id"]), no, c["name"] if c["name"] != title and re.search("[ぁ-ヿ一-鿿]", c["name"]) else "", title, ",".join(str(s["id"]) for s in c.get("species") or []),
                         "" if stamped and stamped[1] != year else year, code, "; ".join(where), ", ".join(x for x in extra if x not in where), "" if no and (where or name in DECKS) else first(text), m[1] if (m := LANGUAGE.match(text)) else "", "dex" if dexno else ""])
            who.append("" if "Illust Contest" in "; ".join(where) else c.get("credit") or "")        # not the names of people who won a colouring contest
    same = Counter(tuple(r[1:9]) for r in rows); pairs = Counter((*r[1:9], a) for r, a in zip(rows, who)); seen = set(); keep = []
    for r, artist in zip(rows, who):              # two cards that read the same: the artist printed on them tells them apart
        key = tuple(r[1:9])
        if same[key] > 1 and (n := pairs[(*key, artist)]) > 1: why = f"{n} different cards, kept as one entry"      # kept as one entry that says so
        else: why = f"art by {artist}" if same[key] > 1 and artist else ""
        r[8] = ", ".join(x for x in (r[8], why) if x)
        if tuple(r[1:9]) in seen: continue
        seen.add(tuple(r[1:9])); keep.append(r)
    return out + [" | ".join(x.replace("|", "/") for x in r).rstrip(" |") for r in keep] + [""]


def main(folder: Path, out: Path) -> None:
    have: dict[str, set[str]] = {}
    for l in out.with_name("tcg.txt").read_text(encoding="utf-8").splitlines():
        if l[:1] == "@": sid = l[2:].split(" | ")[1]
        elif l and l[0] != "#": have.setdefault(sid, set()).add(re.match(r"0*(\w*)", l)[1])
    text = ["# Made by data/build_cardcorpus.py from https://github.com/cardcorpus/pokemon-card-dataset (CC BY 4.0). Don't edit by hand.",
            "# @ set | set name | its file there          & another list with the same names | numbers compared",
            "# id | number printed on the card | Japanese name | English name | Pokédex numbers | year | version | given out | which one | what the list says about it | language, if not Japanese | dex: the card prints its Pokédex number, not a card number", ""]
    for name, sid in SETS.items(): text += lines(folder, name, sid or name, None, set())
    for name in DECKS: text += lines(folder, name, name, None, set())
    for name, (sid, label) in REST.items(): text += lines(folder, name, sid, label, have[sid])
    for name, (sid, label, only) in MISSING.items(): text += lines(folder, name, sid, label, set(), only)
    save(out, text)
    save(out.with_name("cardcorpus_en.txt"), [text[0], "# English sets, in the columns of cardcorpus.txt and one more: the numbers on a teaching deck's cards, which give their order of play.",
                                              "# = a fact of every card in the set          ? a note for every card in the set", "", *english(folder, out.with_name("tcg.txt"))])
    save(out.with_name("cardcorpus_more.txt"), [text[0], "# Cards in other languages whose picture was printed in neither English nor Japanese, in the columns of cardcorpus.txt. The third column is the name in the card's language.",
                                                "# & names: that list gives the names, and not the numbers          ? a note for every card in the set", "", *abroad(folder)])


def save(out: Path, text: list[str]) -> None:
    old = {c.id for c in cardcorpus(out)} if out.exists() else set(); new = out.with_suffix(".new"); new.write_text("\n".join(text), encoding="utf-8")
    ids = [c.id for c in cardcorpus(new)]; gone = old - set(ids)
    if gone or len(ids) != len(set(ids)): raise SystemExit(f"Refused: {len(gone)} ids would be lost ({sorted(gone)[:5]}), {len(ids) - len(set(ids))} doubled. See {new}.")
    new.replace(out); print(f"{len(ids)} entries")


if __name__ == "__main__": main(Path(sys.argv[1]), Path(__file__).with_name("cardcorpus.txt"))
