# Immich eurosearch — älykäs haku 38 eurooppalaisella kielellä

[![tests](https://github.com/NikoProV1/immichbettersearch/actions/workflows/test.yml/badge.svg)](https://github.com/NikoProV1/immichbettersearch/actions/workflows/test.yml) [![release](https://img.shields.io/github/v/release/NikoProV1/immichbettersearch)](https://github.com/NikoProV1/immichbettersearch/releases) [![license: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

[🇬🇧 English](README.md) · **🇫🇮 Suomeksi**

![immichbettersearch: kirjoitusvirheiden korjaus, käännös sekä päivämäärä- ja paikkasuodattimet Immichin hakuun](docs/social-preview.png)

Lisäosa itse ylläpidettyyn [Immichiin](https://immich.app). Sen avulla **älykäs haku toimii omalla kielelläsi**. Lisäosa toimii Immichin edessä: se korjaa kirjoitusvirheet, kääntää haun englanniksi pienellä paikallisella mallilla ja muuttaa päivämäärät ja paikat suodattimiksi. Immich-sovelluksiin ei tarvitse tehdä muutoksia.
Kaikki toimii omalla palvelimellasi. Kuvat tai haut eivät lähde minnekään.

> Ei ole Immich-projektin virallinen osa. Immich on omistajiensa tavaramerkki.

**Kielet (38):** albania, baski, bosnia, bulgaria, englanti, espanja, galicia, hollanti, iiri, islanti, italia, katalaani, kreikka, kroatia, latvia, liettua, luxemburg\*, makedonia, malta, norja, portugali, puola, ranska, romania, ruotsi, saksa, serbia (latinalainen ja kyrillinen), slovakki, sloveeni, suomi, tanska, tšekki, turkki, ukraina, unkari, valkovenäjä, venäjä, viro.
\* Luxemburgin haut välitetään Immichille kääntämättä, koska kielelle ei ole hyvää käännösmallia.

## Miksi?

Immichin CLIP-mallit ymmärtävät englantia paljon paremmin kuin muita kieliä, ja yksikin kirjoitusvirhe heikentää tuloksia. Immichin monikieliset mallit auttavat, mutta ne ovat suuria ja hitaita indeksoida. Lisäosa muokkaa jokaisen haun mallille ymmärrettävään muotoon:

| Vaihe | Esimerkki |
|---|---|
| Kirjoitusvirheiden korjaus (Hunspell / Voikko, 32 kieltä + englanti) | `kiora lumesa` → koira lumessa, `motorrcycle` → motorcycle |
| Käännös englanniksi ([OPUS-MT](https://github.com/Helsinki-NLP/Opus-MT), CTranslate2, CPU) | `собака играет в снегу` → the dog plays in the snow |
| Monimerkityksiset lyhyet haut: haetaan 2–3 todennäköisimmällä käännöksellä | `φάρος` → beacon · lighthouse |
| Hallusinaatiosuoja | käännöstä ei käytetä, jos sillä ei ole yhtään yhteistä sanaa sana kerrallaan tehdyn käännöksen kanssa tai jos se on moninkertaisesti hakua pidempi |
| Päivämäärät ja vuodenajat | `koira pariisissa talvella` → "dog in Paris" + suodatin joulu–helmikuulle |
| Paikat omasta kirjastosta | `koira pariisissa` → kaupunkisuodatin, jos kuvien GPS-tiedoissa on Pariisi |
| Haku myös alkuperäisellä tekstillä, tulokset yhdistetään (reciprocal rank fusion) | auttaa, kun käännöksestä katoaa vivahde |
| Kielen tunnistus, kun sovellus on englanniksi | `perro en la playa` englanninkielisessä sovelluksessa → espanja; `hund på stranden` (ruotsi, tanska ja norja tasan) kelpaa, koska kaikki kolme kääntävät sen samoin |

- Lisäosa toimii **mobiilisovelluksessa, verkkokäyttöliittymässä ja API:ssa**, koska se on Immichin edessä.
- Jokainen haku tehdään käyttäjän omalla istunnolla, joten kukin näkee vain omat kuvansa.
- Jos lisäosassa tapahtuu virhe, alkuperäinen haku menee Immichille muuttamattomana. Haku ei siis koskaan rikkoudu lisäosan takia.

## Vertailu

Lukittu **1428 haun joukko 38 kielellä** (perussanat, fraasit, kirjoitusvirheet, automallit), 256 CC0-kuvaa
45 aiheesta. P@5 = oikeiden kuvien osuus viidestä ensimmäisestä; MRR = 1 / ensimmäisen oikean kuvan sija. Painot
viritettiin vain erillisellä dev-joukolla (608 hakua). Tarkemmin ja toisto-ohjeet: [`benchmark/`](benchmark/).

| Model | Immich P@5 | eurosearch P@5 | Immich MRR | eurosearch MRR | queries |
|---|---|---|---|---|---|
| `ViT-B-16-SigLIP2__webli` | 0.664 | **0.817** | 0.743 | **0.886** | 1428 |
| `nllb-clip-large-siglip__mrl` | 0.732 | **0.829** | 0.814 | **0.898** | 1428 |

Hakutyypeittäin (P@5):

| group | ViT-B-16-SigLIP2 Immich | eurosearch | nllb-clip-large-siglip Immich | eurosearch |
|---|---|---|---|---|
| basic | 0.68 | 0.82 | 0.74 | 0.84 |
| model | 0.89 | 0.85 | 0.87 | 0.85 |
| phrase | 0.72 | 0.88 | 0.79 | 0.87 |
| typo | 0.52 | 0.74 | 0.62 | 0.75 |

<details><summary>Kielittäin (P@5)</summary>

| lang | ViT-B-16-SigLIP2 Immich | eurosearch | nllb-clip-large-siglip Immich | eurosearch |
|---|---|---|---|---|
| be | 0.47 | 0.71 | 0.85 | 0.78 |
| bg | 0.81 | 0.87 | 0.89 | 0.88 |
| bs | 0.72 | 0.83 | 0.49 | 0.82 |
| ca | 0.76 | 0.80 | 0.82 | 0.78 |
| cs | 0.73 | 0.86 | 0.80 | 0.83 |
| da | 0.72 | 0.81 | 0.82 | 0.83 |
| de | 0.81 | 0.88 | 0.85 | 0.86 |
| el | 0.77 | 0.79 | 0.80 | 0.79 |
| en | 0.88 | 0.90 | 0.88 | 0.89 |
| es | 0.83 | 0.87 | 0.85 | 0.87 |
| et | 0.54 | 0.76 | 0.78 | 0.82 |
| eu | 0.27 | 0.81 | 0.37 | 0.86 |
| fi | 0.65 | 0.82 | 0.72 | 0.86 |
| fr | 0.78 | 0.84 | 0.81 | 0.85 |
| ga | 0.13 | 0.73 | 0.25 | 0.69 |
| gl | 0.67 | 0.71 | 0.66 | 0.65 |
| hr | 0.75 | 0.87 | 0.87 | 0.87 |
| hu | 0.74 | 0.85 | 0.77 | 0.83 |
| is | 0.32 | 0.76 | 0.51 | 0.76 |
| it | 0.78 | 0.88 | 0.84 | 0.89 |
| lb | 0.52 | 0.52 | 0.80 | 0.80 |
| lt | 0.64 | 0.80 | 0.71 | 0.81 |
| lv | 0.54 | 0.77 | 0.34 | 0.80 |
| mk | 0.71 | 0.80 | 0.83 | 0.80 |
| mt | 0.24 | 0.61 | 0.40 | 0.68 |
| nl | 0.81 | 0.88 | 0.85 | 0.88 |
| no | 0.73 | 0.83 | 0.61 | 0.83 |
| pl | 0.83 | 0.87 | 0.85 | 0.88 |
| pt | 0.79 | 0.86 | 0.86 | 0.84 |
| ro | 0.73 | 0.88 | 0.85 | 0.90 |
| ru | 0.79 | 0.88 | 0.79 | 0.87 |
| sk | 0.77 | 0.87 | 0.88 | 0.88 |
| sl | 0.70 | 0.88 | 0.87 | 0.86 |
| sq | 0.47 | 0.83 | 0.49 | 0.81 |
| sr | 0.60 | 0.84 | 0.72 | 0.88 |
| sv | 0.74 | 0.87 | 0.81 | 0.89 |
| tr | 0.83 | 0.87 | 0.83 | 0.85 |
| uk | 0.69 | 0.85 | 0.74 | 0.85 |
</details>

Rehellisesti: monikielisellä NLLB-mallilla muutama kieli heikkenee hieman (valkovenäjä .85 → .78, katalaani .82 → .78,
makedonia .83 → .80), samoin automallihaut ("Ferrari F40", .87 → .85). Suurimmat hyödyt saavat kielet, joita CLIP
tuskin tuntee: iiri .25 → .69, baski .37 → .86, malta .40 → .68, islanti .51 → .76, sekä kirjoitusvirheet
(.62 → .75). Ensimmäinen validointiajo (ennen englannin kirjoitusvirhebugin korjausta) antoi P@5-arvot .810 / .819.

## Asennus (Docker)

Edellytykset: Immich ja Docker Compose 2.24 tai uudempi. Lisäksi tarvitaan noin 1 Gt RAM-muistia ja 0,1–0,3 Gt levytilaa kieltä kohden.

```bash
cd /polku/immichiin           # kansio, jossa on Immichin docker-compose.yml
git clone https://github.com/NikoProV1/immichbettersearch eurosearch
# valinnainen: vain tarvitsemasi kielet (oletuksena kaikki)
echo "EUROSEARCH_LANGUAGES=fi,sv,de" >> .env
docker compose -f docker-compose.yml -f eurosearch/docker/docker-compose.eurosearch.yml up -d
docker logs -f eurosearch_models      # ensimmäisellä kerralla lataa ja muuntaa mallit, sitten sammuu
docker logs -f eurosearch             # "eurosearch on 0.0.0.0:3011 ... languages: fi,sv,de"
```

Komento hakee valmiit imaget (amd64 ja arm64) GitHubista. Lisää `--build`, jos haluat rakentaa ne itse kloonatusta kansiosta. Päivitys: `git -C eurosearch pull`, sitten sama komento sanalla `pull` sanan `up -d` tilalla, ja lopuksi `up -d`.

Portti 2283 siirtyy pienelle Caddy-välityspalvelimelle. Se ohjaa `POST /api/search/smart` -pyynnöt eurosearchille ja kaiken muun suoraan Immichille. Kun eurosearch ei ole käynnissä (esimerkiksi mallien ensimmäisen rakennuksen aikana), älykäs haku menee suoraan Immichille, joten Immich pysyy käytettävänä. Jos sinulla on jo oma reverse proxy, ohjaa vain tämä yksi polku osoitteeseen `eurosearch:3011` ja jätä Caddy-palvelu pois.

**Suositeltu malli:** valitse Immichissä *Administration → Settings → Machine Learning → Smart Search* -kohdasta `ViT-B-16-SigLIP2__webli` ja aja Smart Search -työ kaikille kuville. Malli on tarkka ja nopea indeksoida. Jos käytät mallia `nllb-clip-large-siglip__mrl`, aseta `EUROSEARCH_FUSE_WEIGHT=0` ja `EUROSEARCH_ALT_WEIGHT=0` (viritetty dev-joukolla).

### Asetukset

Lisää asetukset Immichin `.env`-tiedostoon etuliitteellä `EUROSEARCH_` (esim. `EUROSEARCH_FUSE_WEIGHT=0`) ja aja `docker compose ... up -d` -komento uudelleen.

| Muuttuja | Oletus | Merkitys |
|---|---|---|
| `LANGUAGES` | kaikki | käännettävät kielet pilkuilla erotettuina |
| `DEFAULT_LANGUAGE` | – | kieli, jota käytetään, kun sovellus ei kerro kieltä |
| `FUSE_WEIGHT` | 0.5 | alkuperäisellä tekstillä tehdyn lisähaun paino (0 = pois) |
| `ALT_WEIGHT` | 0.5 | 1–2 sanan hakujen vaihtoehtoisten käännösten paino (0 = pois) |
| `SPELL`, `DETECT`, `PLACES` | 1 | arvo 0 kytkee pois kirjoitusvirheiden korjauksen, kielen tunnistuksen tai paikkasuodattimet |
| `MAX_TIED` | 3 | jos tunnistus menee tasan enintään näin monen kielen kesken, kaikki käännetään ja haku hyväksytään, jos käännökset ovat samat (0 = pois) |
| `DELEGATE` | – | kielet, jotka välitetään muuttamattomina toiselle hakupalvelulle, esim. `fi=http://oma-hakupalvelu:2295`; jos se ei vastaa, haku menee Immichille |
| `VERSION` | `0.1` | haettava image-versio (`0.1` saa 0.1.x-korjaukset, `latest` jokaisen julkaisun) |
| `MAX_LOADED_MODELS` | 8 | muistissa pidettävien käännösmallien määrä (kukin noin 100–300 Mt) |

## Rajoitukset

- Käännökset ovat hyvin lyhyiden tekstien konekäännöksiä. Yksittäiset sanat ovat vaikeimpia, ja siksi haetaan myös vaihtoehtoisilla käännöksillä.
- Vertailun hakulistat on kirjoittanut tekoälyavustaja, ei äidinkielinen puhuja. Korjaukset ovat erittäin tervetulleita.
- Vuodenajat ja kuukaudet muuttuvat suodattimeksi kuvan ottokuukauden mukaan. Ilmaukset kuten "kesämökki" tai "ruskan värit" jätetään ennalleen.

## Kehitys

```bash
python3 -m unittest discover -s tests -v
python3 -m eurosearch.server --try fi "kiora lumesa" "koira pariisissa talvella"   # vaatii mallit hakemistossa $MODELS_DIR
```

Vertailuskriptit ja lukitut hakujoukot: [`benchmark/`](benchmark/). Mallit: `tools/build_models.py`.

## Lisenssi

MIT. Käännösmallit: OPUS-MT (CC-BY 4.0, Helsingin yliopisto). Sanakirjat: Linux-jakelusi Hunspell- ja Voikko-paketit, kukin oman lisenssinsä alaisena.
