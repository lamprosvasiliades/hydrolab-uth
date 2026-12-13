# Οδηγός Διαχείρισης Ιστοσελίδας HydroLab (`ADMIN_GUIDE.md`)

**Εργαστήριο Υδρολογίας και Ανάλυσης Υδατικών Συστημάτων (HydroLab)**  
Τμήμα Πολιτικών Μηχανικών · Πανεπιστήμιο Θεσσαλίας

Ο παρών οδηγός εξηγεί βήμα-βήμα πώς να διαχειρίζεστε το περιεχόμενο της ιστοσελίδας **χωρίς να γράφετε κώδικα**, πώς να ρυθμίζετε τα API keys και τον εβδομαδιαίο συγχρονισμό δημοσιεύσεων, πώς να εγκρίνετε τα αυτόματα Pull Requests και πώς να εκτελείτε το site τοπικά ή να το δημοσιεύετε.

---

## 1. Προσθήκη & Ενημέρωση Περιεχομένου (No-Code μέσω Pages CMS)

Η ιστοσελίδα διαθέτει έτοιμο αρχείο ρύθμισης `.pages.yml` για το **Pages CMS** — ένα δωρεάν, ανοιχτού κώδικα περιβάλλον διαχείρισης που συνδέεται απευθείας με το GitHub repository χωρίς ξεχωριστό server ή βάση δεδομένων.

### Αρχική σύνδεση στο Pages CMS (1 φορά)
1. Ανεβάστε το repository στο GitHub.
2. Επισκεφθείτε το [https://app.pagescms.org](https://app.pagescms.org) και συνδεθείτε με τον λογαριασμό σας στο GitHub.
3. Επιλέξτε το repository του HydroLab (κλάδος `main`). Το Pages CMS θα αναγνωρίσει αυτόματα το `.pages.yml` και θα εμφανίσει στο αριστερό μενού τις ενότητες:
   - **Νέα & Εκδηλώσεις (News & Events)**
   - **Μέλη Εργαστηρίου (People)**
   - **Ερευνητικά Προγράμματα (Projects)**
   - **Ρυθμίσεις Εβδομαδιαίου Sync (`data/members.json`)**

### α) Πώς προσθέτω ή ενημερώνω ένα Μέλος & Φωτογραφία
1. Στο Pages CMS, επιλέξτε **Μέλη Εργαστηρίου (People)** → **Add an entry** (ή επιλέξτε ένα υπάρχον μέλος).
2. Συμπληρώστε τα πεδία σε Ελληνικά & Αγγλικά (`nameEl`, `nameEn`, `roleEl`, `roleEn`, `bioEl`, `bioEn`), επιλέξτε κατηγορία (`faculty`, `postdoc`, `phd`, `collaborator`, `alumni`) και δώστε ένα μοναδικό `slug` (π.χ. `maria-papadopoulou`).
3. **Φωτογραφία:** Στο πεδίο **Φωτογραφία Προφίλ**, πατήστε upload για να ανεβάσετε εικόνα (αποθηκεύεται αυτόματα στο `public/images/members/`). Προτείνεται τετράγωνη εικόνα 400×400px (JPG/PNG/WebP).
4. **Για να ενταχθεί το νέο μέλος στον εβδομαδιαίο συγχρονισμό δημοσιεύσεων:** Ανοίξτε στο Pages CMS την ενότητα **Ρυθμίσεις Εβδομαδιαίου Sync (`data/members.json`)** και προσθέστε μια εγγραφή με το **ίδιο `slug`** και τα εξωτερικά IDs του μέλους (`orcid_id`, `scopus_author_id`, `google_scholar_id`, `openalex_author_id`, `personal_website_url`).
5. Πατήστε **Save** — το site θα χτιστεί και θα ενημερωθεί αυτόματα σε ~1 λεπτό!

### β) Πώς προσθέτω ή ενημερώνω ένα Ερευνητικό Πρόγραμμα (Project)
1. Στο Pages CMS, επιλέξτε **Ερευνητικά Προγράμματα (Projects)** → **Add an entry**.
2. Συμπληρώστε `slug`, `acronym`, τίτλο/σύνοψη (EL/EN), `status` (`active` ή `completed`), έτος έναρξης/λήξης, φορέα χρηματοδότησης και προαιρετικά προϋπολογισμό & σύνδεσμο.
3. Στη λίστα **Slugs Εμπλεκόμενων Μελών HydroLab** (`members`), προσθέστε τα slugs των μελών που συμμετέχουν (π.χ. `nikitas-mylopoulos`, `lampros-vasiliades`). Το έργο θα εμφανιστεί **αυτόματα** και στις ατομικές σελίδες αυτών των μελών.
4. Ενεργοποιήστε το **Επιλεγμένο στην Αρχική (`featured`)** αν θέλετε να προβάλλεται στην Αρχική σελίδα.

### γ) Πώς δημοσιεύω μια Ανακοίνωση / Εκδήλωση (News)
1. Επιλέξτε **Νέα & Εκδηλώσεις** → **Add an entry**.
2. Ορίστε ημερομηνία, κατηγορία (*Ανακοίνωση, Συνέδριο, Διάκριση, Θέση*), τίτλο, περίληψη και κείμενο σε Ελληνικά και Αγγλικά, και πατήστε **Save**.

### δ) Μαθήματα & Υποδομές
- Τα μαθήματα βρίσκονται στο `src/content/courses/courses.json` και οι υποδομές/λογισμικό (`UTHBAL`, `UTHRL`) στο `src/content/infrastructure/research.json`. Μπορούν να ενημερωθούν απευθείας από το GitHub Web UI (εικονίδιο μολυβιού *Edit this file*). Το αυστηρό **Zod schema validation** (`src/content.config.ts`) εγγυάται ότι τυχόν τυπογραφικό λάθος σε πεδίο θα εντοπιστεί πριν δημοσιευτεί το site.

---

## 2. Ρύθμιση API Keys & GitHub Secrets / Variables

Για τον εβδομαδιαίο συγχρονισμό δημοσιεύσεων, το **ORCID Public API**, το **Crossref** και το **OpenAlex** λειτουργούν **δωρεάν χωρίς κανένα API key**. Προαιρετικά μπορείτε να ενεργοποιήσετε Scopus, αυξημένα όρια OpenAlex ή auto-merge από τις ρυθμίσεις του GitHub repository:

Μεταβείτε στο GitHub repository → **Settings** → **Secrets and variables** → **Actions**:

### Secrets (Κρυφά κλειδιά — καρτέλα *Secrets*)
| Όνομα Secret | Υποχρεωτικό; | Περιγραφή |
|---|---|---|
| `ELSEVIER_API_KEY` | Προαιρετικό | Ενεργοποιεί τη συλλογή από το **Scopus API** για όσα μέλη έχουν συμπληρωμένο `scopus_author_id` στο `data/members.json`. Αποκτάται δωρεάν από το [dev.elsevier.com](https://dev.elsevier.com/). |
| `OPENALEX_API_KEY` | Προαιρετικό | Αυξάνει το όριο αιτημάτων του **OpenAlex API** σε περίπτωση rate limiting από shared GitHub runners. |

### Variables (Ρυθμίσεις λειτουργίας — καρτέλα *Variables*)
| Όνομα Variable | Προεπιλογή | Περιγραφή |
|---|---|---|
| `HYDROLAB_CONTACT_EMAIL` | `hydrolab@uth.gr` | Email επικοινωνίας για το polite pool των OpenAlex / Crossref APIs. |
| `ENABLE_GOOGLE_SCHOLAR` | `false` | Ορίστε `true` αν θέλετε να επιχειρείται και fallback ανάκτηση από Google Scholar (με αυτόματη προστασία από CAPTCHA). |
| `AUTO_MERGE_SYNC` | `false` | Ορίστε `true` αν θέλετε τα εβδομαδιαία PRs δημοσιεύσεων να συγχωνεύονται **αυτόματα** εφόσον περάσουν επιτυχώς όλοι οι έλεγχοι build (απαιτεί ενεργοποιημένο *Allow auto-merge* στις ρυθμίσεις του repo). |
| `ENABLE_GITHUB_PAGES` | `false` | Ορίστε `true` για αυτόματο deploy στο GitHub Pages μετά από κάθε push στον κλάδο `main`. |
| `SITE_URL` | `https://hydrolab.civ.uth.gr` | Το τελικό domain της ιστοσελίδας (χρησιμοποιείται σε canonical URLs, OpenGraph & `sitemap-index.xml`). |
| `BASE_PATH` | `/` | Αφήστε `/` για custom domain (`hydrolab.civ.uth.gr`) ή ορίστε `/<repo-name>/` αν φιλοξενείται σε υποφάκελο του GitHub Pages. |

---

## 3. Έλεγχος & Έγκριση Εβδομαδιαίων Pull Requests Δημοσιεύσεων

Κάθε **Κυριακή στις 03:00 UTC** (ή οποτεδήποτε χειροκίνητα από **Actions → Weekly Publications Sync → Run workflow**):

1. Το workflow εκτελεί το `scripts/sync_publications.py` και τρέχει έλεγχο `npm run build` (Zod validation + Astro static build).
2. Αν εντοπιστούν νέες δημοσιεύσεις ή εμπλουτισμοί metadata, ανοίγει αυτόματα ένα **Pull Request** με τίτλο **`Weekly Publications Sync — HydroLab`**.
3. Στην περιγραφή του Pull Request θα δείτε:
   - Σύνοψη αλλαγών (π.χ. `+3 journal papers, +1 conference paper, 2 metadata updates`).
   - Πίνακα υγείας κάθε πηγής (OpenAlex, ORCID, Crossref, Scopus, Google Scholar, Personal Sites).
   - Λίστα με τις νεο-εντοπισμένες δημοσιεύσεις και τα DOIs τους.
4. **Έγκριση με 1 κλικ:** Ελέγξτε τη λίστα, βεβαιωθείτε ότι τα checks είναι πράσινα (✓) και πατήστε **Merge pull request**. Η ιστοσελίδα θα ενημερωθεί αυτόματα!

### Πώς προστατεύω χειροκίνητες αλλαγές ή αφαιρώ μια λανθασμένη δημοσίευση;
Επεξεργαστείτε το αρχείο `data/manual_overrides.json`:
- **`overrides`**: Προσθέστε το κανονικοποιημένο DOI (ή το `id` της δημοσίευσης) για να ορίσετε μόνιμα `featured: true`, `projectIds: ["drm-frame"]`, `pdfUrl: "..."` ή προσαρμοσμένα `topics`. Αυτά τα πεδία **δεν αντικαθίστανται ποτέ** από το εβδομαδιαίο sync.
- **`exclude_ids`**: Προσθέστε εδώ το DOI ή το `id` οποιασδήποτε εγγραφής δεν ανήκει στο εργαστήριο (π.χ. συνωνυμία), ώστε να αφαιρεθεί οριστικά και να μην επανεμφανιστεί σε μελλοντικό sync.

```json
{
  "overrides": {
    "10.3390/hydrology11040049": {
      "featured": true,
      "projectIds": ["snf-nitrate-groundwater"],
      "pdfUrl": "https://www.mdpi.com/2306-5338/11/4/49/pdf",
      "topics": ["Groundwater & Water Quality", "Climate Change"]
    }
  },
  "exclude_ids": [
    "10.1000/false-positive-doi"
  ]
}
```

---

## 4. Τοπική Εκτέλεση, Δοκιμές & Εξαγωγή για Hosting

### Προαπαιτούμενα
- **Node.js 22+** & **npm**
- **Python 3.12+** (χωρίς πρόσθετα pip packages!)

### Βασικές εντολές
```bash
# 1. Εγκατάσταση dependencies (πρώτη φορά)
npm install

# 2. Τοπικός development server με live reload
npm run dev

# 3. Παραγωγή τελικού στατικού site στον φάκελο dist/
npm run build

# 4. Προεπισκόπηση του παραγωγικού dist/
npm run preview

# 5. Αυτόματος έλεγχος SEO, Accessibility, JSON-LD & σπασμένων links
python3 scripts/check_site.py
```

### Τοπική εκτέλεση του Sync Pipeline
```bash
# Δοκιμαστική εκτέλεση (dry-run — ΔΕΝ τροποποιεί αρχεία)
python3 scripts/sync_publications.py --dry-run

# Πραγματική ενημέρωση του data/publications.json
python3 scripts/sync_publications.py --write --summary-file /tmp/sync_summary.md

# Εκτέλεση unit tests αποδιπλοποίησης & προστασίας overrides
python3 -m unittest discover -s scripts -p "test_*.py" -v
```

### Επιλογές Δημοσίευσης (Hosting — Μηδενικό Κόστος)
1. **GitHub Pages:** Ενεργοποιήστε **Settings → Pages → Source: GitHub Actions** και ορίστε το Repository Variable `ENABLE_GITHUB_PAGES=true`.
2. **Cloudflare Pages:** Συνδέστε το GitHub repository στο Cloudflare Pages με Build command `npm run build` και Output directory `dist`.
3. **Server Πανεπιστημίου Θεσσαλίας (`civ.uth.gr`):** Τρέξτε `npm run build` (ή κατεβάστε το έτοιμο artifact `hydrolab-static-dist` από την καρτέλα **GitHub Actions**) και ανεβάστε το περιεχόμενο του φακέλου `dist/` μέσω SFTP/SCP στον web root του `hydrolab.civ.uth.gr`. Δεν απαιτείται PHP, Node.js ή βάση δεδομένων στον server!
