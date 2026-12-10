# Telekom Huawei ONT za Home Assistant

[English](README.md)

Za Telekomov **Huawei HG8145X6-6Te**. U Home Assistantu možeš da proveriš optički signal, uključiš ili ugasiš Wi-Fi po opsegu i podesiš restart rutera. Integracija komunicira sa ruterom preko kućne mreže i radi bez MQTT-a.

Provereno na firmveru **V5R022C10S650** i Home Assistant Core **2026.12.1**.

## Instalacija i prijava

1. U Home Assistantu **2026.11 ili novijem** otvori [Telekom Huawei ONT u Marketplace-u](https://my.home-assistant.io/redirect/marketplace_repository/?owner=krcha&repository=home-assistant-telekom-huawei-ont&category=integration). Ako se pojavi zahtev, poveži GitHub nalog.
2. Izaberi **Install**, pa **Add integration**. [Otvori obrazac za povezivanje rutera](https://my.home-assistant.io/redirect/config_flow_start/?domain=huawei_ont)
3. Unesi iste podatke koje koristiš za prijavu na ruter. U obrascu su već upisane sledeće vrednosti za Telekom.

| Adresa | Korisničko ime | Lozinka |
| --- | --- | --- |
| `192.168.1.1` | `admin` | `20HWont17.` |

Tačka je deo lozinke. Ako uneseš samo IP adresu, podaci za prijavu se šalju nešifrovano preko HTTP-a. Koristi `https://` ako ruter podržava HTTPS i Home Assistant prihvata njegov sertifikat.

Ruter ćeš naći pod **Settings → Devices & services → Telekom Huawei ONT**. Ako kasnije promeniš adresu ili lozinku, u meniju integracije izaberi **⋮ → Reconfigure**.

Ako instaliraš preko **Settings → Marketplace → Add from link**, nalepi `https://github.com/krcha/home-assistant-telekom-huawei-ont`. Za ručnu instalaciju preuzmi [poslednje izdanje](https://github.com/krcha/home-assistant-telekom-huawei-ont/releases/latest), kopiraj direktorijum `huawei_ont` iz `custom_components` u `config/custom_components/`, restartuj Home Assistant i otvori obrazac za povezivanje.

## Restart rutera

Dugme **Restartuj ruter** pokreće restart odmah. Internet veza se tada nakratko prekida. Za automatski restart postoje dve mogućnosti.

| Kada želiš restart | Kako da ga podesiš |
| --- | --- |
| **U tačno vreme**, recimo ponedeljkom u 04:00 i subotom u 06:30 | U podešavanjima integracije otvori **Configure → Po danima u nedelji**. Dodaj vreme, označi dane i izaberi **Uključi zakazani restart**. |
| **Posle određenog broja dana rada**, čak i kad je Home Assistant ugašen | Otvori **Configure → Posle više dana rada**. Izaberi najmanji broj dana rada (1–365), najranije i najkasnije vreme, uključi pravilo i potvrdi. |

**Nedeljni raspored** je u početku isključen. Koristi vremensku zonu Home Assistanta i preskače termine dok je HA ugašen. Preklapanje termina ili prelazak na zimsko vreme neće pokrenuti drugi restart u istom minutu. Kad isključiš raspored, termini ostaju sačuvani.

**Restart na ruteru** sa postavkom **15 dana, 02:00–05:30** znači da Huawei nakon 15 dana rada čeka slab saobraćaj u tom periodu. Kraj mora biti kasnije istog dana. Oba vremena se čuvaju zajedno, pa ceo period možeš da pomeriš jednim upisom. Atributi prekidača prikazuju prag saobraćaja (`traffic_limit_kbps`) i trajanje u minutima (`quiet_minutes`). Svaki raspored ima svoj prekidač.

### Kartica za automatski restart

Pri uređivanju kontrolne table dodaj karticu **Manual** i nalepi sledeći YAML. Umesto ID-ja iz primera upiši ID prekidača **Raspored restarta** sa stranice rutera.

```yaml
type: custom:huawei-ont-restart-card
entity: switch.huawei_hg8145x6_6te_restart_schedule
language: sr
```

Pritisni **Izmeni** pored željenog pravila. Za nedeljni raspored koristi **Dodaj termin**. Za restart na ruteru izaberi 7, 15, 30 ili drugi broj dana, pa period **Od** i **Do**. **Sačuvaj** primenjuje sve izmene zajedno, a **Otkaži** ih odbacuje. Izmene ćeš videti i u podešavanjima integracije. Red `language: sr` možeš izostaviti ako želiš da kartica prati jezik Home Assistanta.

## Wi-Fi i mreža za goste

- **Wi-Fi 2,4 GHz** i **Wi-Fi 5 GHz** imaju zasebne prekidače. Gašenje opsega prekida vezu svim uređajima na njemu, uključujući goste. Ako je i Home Assistant povezan preko tog opsega, za ponovno uključivanje treba mu druga veza do rutera, na primer Ethernet.
- **Guest Wi-Fi** uključuje ili gasi već podešenu mrežu za goste. U susednom polju možeš da promeniš njen naziv (SSID, do 32 UTF-8 bajta). Za novu mrežu prvo dodaj sekundarni SSID u podešavanjima rutera, izaberi WPA2-Personal sa AES šifrovanjem, pa u HA pritisni **Očitaj dijagnostiku**. Pristup gostiju kućnoj mreži zavisi od podešavanja izolacije na ruteru.

## Senzori i očitavanje

| Grupa | Šta vidiš |
| --- | --- |
| Optika | Status GPON registracije, prijemnu i predajnu snagu signala (dBm), temperaturu i napon optičkog modula i struju lasera |
| Ruter | Opterećenje procesora, zauzeće memorije i broj povezanih uređaja, posebno za Wi-Fi i kabl |
| Kućna mreža | Dostupnost stranice za prijavu, prosečan odziv i gubitak paketa između HA i rutera |
| Poslednja dijagnostika | Vreme poslednjeg uspešnog detaljnog očitavanja. Za novo očitavanje pritisni **Očitaj dijagnostiku**. |

Svakih **15 minuta** HA proverava stranicu za prijavu i šalje tri pinga. U **Configure → Provere dostupnosti** možeš izabrati **10, 15, 30 ili 60 minuta**. Detaljno očitavanje radi otprilike jednom na sat. Za njega i za komande ruteru HA otvara kratku administratorsku sesiju i na kraju šalje zahtev za odjavu.

Ako je administratorska sesija zauzeta, HA ponovo pokušava pri sledećoj proveri. Posle dva sata bez uspešnog očitavanja detaljni senzori prikazuju da su nedostupni. Ako nedostaju samo podaci o odzivu i gubitku paketa, proveri može li uređaj na kojem radi HA da pošalje ICMP ping ruteru.

## Ako prelaziš sa starog MQTT monitora

Kad se novi uređaj pojavi u HA, na njega prebaci kartice i automatizacije. Zatim isključi stari Huawei monitor i njegov raspored da oba sistema ne bi slala iste komande.

## Kod i testovi

Integracija je napisana u Pythonu. Komunikacija sa ruterom je u datoteci [router.py](custom_components/huawei_ont/router.py). JavaScript se koristi za [karticu za automatski restart](custom_components/huawei_ont/restart-card.js).

Testovi koriste simulirani ruter. Pokreni ih iz korena repozitorijuma u okruženju sa instaliranim Home Assistantom i zavisnostima integracije.

```sh
python -m unittest discover -s tests -v
```
