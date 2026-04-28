## Fjern markering af tekniske forlængelser

Automatisering der identificerer borgere med tagget _"Teknisk forlængelse - sygedagpenge"_ i Momentum og fjerner markeringen, når betingelserne for automatisk afslutning er opfyldt.

## Hvad gør robotten?

1. **Henter borgere** fra Momentum med tagget `Teknisk forlængelse - sygedagpenge` via Momentum API
2. **Filtrerer** borgere med målgruppe `6.6` og den forventede tekniske forlængelsesårsag – disse springes over
3. **Springer over** markeringer der allerede har en slutdato inden for 10 dage
4. **Afslutter markeringen** for de resterende borgere ved at sætte slutdato til dags dato
5. **Registrerer aktivitet** i Odense Kommunes aktivitetssporingssystem

## Forudsætninger

* Python ≥ 3.13
* [`uv`](https://docs.astral.sh/uv/) til pakkehåndtering
* Adgang til **Automation Server** (arbejdskø)
* Adgang til **Momentum** (produktion)
* En **Odense SQL Server**-konto til aktivitetssporing

## Installation

```sh
uv sync
```

## Konfiguration

Kopiér `.env.example` til `.env` og udfyld følgende:

| Variabel | Beskrivelse |
|---|---|
| `ATS_URL` | URL til Automation Server |
| `ATS_TOKEN` | Adgangstoken til Automation Server |

Legitimationsoplysninger til Momentum og SQL Server håndteres via **Automation Server Credentials**:

| Credential-navn | Beskrivelse |
|---|---|
| `Momentum - produktion` | Klient-id, klient-hemmelighed, API-nøgle og ressource til Momentum |
| `Odense SQL Server` | Brugernavn og adgangskode til aktivitetssporing |

## Kørsel

```sh
# Fyld arbejdskøen med borgere
uv run python main.py --queue

# Behandl arbejdskøen
uv run python main.py
```

### Argumenter

| Argument | Beskrivelse |
|---|---|
| `--queue` | Fyld arbejdskøen og afslut (kør ingen behandling) |

## Afhængigheder

| Pakke | Formål |
|---|---|
| `automation-server-client` | Arbejdskø-håndtering |
| `momentum-client` | Integration med Momentum |
| `odk-tools` | Aktivitetssporing |

## Persondatasikkerhed

Robotten behandler personoplysninger på vegne af Odense Kommune, herunder CPR-numre, i forbindelse med sagsbehandling af sygedagpenge. Oplysningerne er underlagt tavshedspligt og behandles i overensstemmelse med GDPR og Odense Kommunes retningslinjer for behandling af persondata.

* Ingen personoplysninger må lægges i dette repository — hverken som testdata, i kode eller i kommentarer
* Legitimationsoplysninger håndteres udelukkende via miljøvariabler (`.env`) og Automation Server Credentials
* `.env`-filen er ekskluderet via `.gitignore` og må aldrig committes

