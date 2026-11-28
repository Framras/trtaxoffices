## Trtaxoffices

TR Revenue Administration list of tax offices for ErpNext.

Adds the `TR Tax Offices` list and a `Vergi Dairesi` link on Customer, Supplier, Lead and Company.

### Source

GİB, "Defterdarlık ve Vergi Daireleri Listesi" (current: 2026-06-18):
https://cdn.gib.gov.tr/api/gibportal-file/file/getFileResources?objectKey=arsiv%2Fyardim-kaynaklar%2Fyararli-bilgiler%2FDefterdarl%C4%B1kveVergiDaireleriListesi.pdf

Only offices with a code are listed; branches (Şube) are part of their office.

### Updating when GİB publishes a new list

1. `pdftotext -layout <list>.pdf list.txt` (poppler-utils)
2. `python -m trtaxoffices.gib_list list.txt <list date, YYYY-MM-DD>`, from the repository root.
   It rewrites `trtaxoffices/fixtures/tr_tax_offices.json` and writes
   `trtaxoffices/patches/data/replacements_<date>.json`.
3. Add a patch like `patches/v16/gib_2026_06_replacements.py` for the new replacements file.
4. `bench --site <site> migrate`

Records are never renamed or deleted. Offices that are no longer in GİB's list are disabled, so
submitted invoices keep the office they were issued with (`Sales Invoice.vergi_dairesi` is a text
copy). The patch only repoints master data (Customer, Supplier, Lead, Company) from a replaced
office to its current record.

#### License

MIT
