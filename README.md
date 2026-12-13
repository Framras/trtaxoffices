## Trtaxoffices

TR Revenue Administration list of tax offices for ErpNext.

Adds the `TR Tax Offices` list and a `Vergi Dairesi` link on Customer, Supplier, Lead and Company.

### Source

GİB, "Defterdarlık ve Vergi Daireleri Listesi" (current: 2026-06-18):
https://cdn.gib.gov.tr/api/gibportal-file/file/getFileResources?objectKey=arsiv%2Fyardim-kaynaklar%2Fyararli-bilgiler%2FDefterdarl%C4%B1kveVergiDaireleriListesi.pdf

Only offices with a code are listed; branches (Şube) are part of their office.

### Closed offices, and what is the user's

The offices are shipped in `trtaxoffices/data/` and taken by every site on install and migrate
(`trtaxoffices.tax_offices.sync`). They are not fixtures, which Frappe would import over the
users' settings on every migrate.

- **Disabled** is the user's: an update never changes it, nor a field the user filled.
- **Out of Standard** and **Merged Into** are ours: when GİB closes or merges an office, the next
  update sets them on every site.
- Forms offer only offices with neither flag.
- Customers, Suppliers, Leads and Companies on a merged office are moved to the office it was
  merged into (through a chain of mergers, to the last one) by the same update.

Records are never renamed or deleted, so submitted invoices keep the office they were issued with
(`Sales Invoice.vergi_dairesi` is a text copy).

### Updating when GİB publishes a new list

1. `pdftotext -layout <list>.pdf list.txt` (poppler-utils)
2. `python -m trtaxoffices.gib_list list.txt <list date, YYYY-MM-DD>`, from the repository root.
   It rewrites `trtaxoffices/data/tr_tax_offices.json` and writes
   `trtaxoffices/patches/data/replacements_<date>.json`. Offices no longer in GİB's list get
   `standard_disabled`; replaced ones also get `merged_into`.
3. Add a patch like `patches/v16/gib_2026_06_replacements.py` for the new replacements file: it
   repoints master data (Customer, Supplier, Lead, Company) from a replaced office to its current record.
4. Release; sites take the list on `bench --site <site> migrate`.

## Dahilde İşleme İzin Belgesi (TR DIIB)

Ticaret Bakanlığı'nın bir şirkete verdiği Dahilde İşleme İzin Belgesi'nin başlık bilgisi: **Belge No**, **Belge Tarihi** ve hak sahibi (bir **Müşteri** ya da kendi **Şirketimiz**). Hak sahibinin adı ve vergi numarası kayıtta saklanır.

- Belge onaylanınca (Submit) numara ve tarih değişmez; yanlışsa iptal edilip düzeltilir (Amend). Aynı hak sahibinde aynı numara iki kez kayıtlı olamaz.
- Müşteri ve Şirket formunun **Bağlantılar → Dahilde İşleme** bölümü o şirketin belgelerini listeler; oradaki **+** hak sahibi dolu yeni bir belge açar.
- DİİB'in kendi **Satırlar** tablosu vardır (TR DIIB Line): her satırın **Satır Kodu** (11 rakam, noktasız, DİİB'de bir kez) ve **DİİB Tanım**ı yalnız o DİİB için geçerlidir; ürünlere bağlı değildir. Satırlar DİİB onaylandıktan sonra da düzeltilebilir (Md.19); belge satırlarında seçilmiş bir satır silinemez.
- Teklif, Satış Siparişi, İrsaliye, Satış Faturası, Satın Alma Siparişi, Alış İrsaliyesi, Alış Faturası, Stok Hareketi, Malzeme Talebi ve Toplama Listesi satırlarında **DİİB**, **DİİB Satırı**, **DİİB Satır Kodu** ve **DİİB Tanım** alanları vardır; aynı adlı oldukları için siparişten faturaya taşınırlar. Satışta yalnız belgenin müşterisinin, alışta yalnız şirketin onaylanmış DİİB'i seçilebilir; stok belgelerinde herhangi bir onaylı DİİB. **DİİB Satırı** seçilen DİİB'in satırlarından biridir; kodu ve tanımı belge satırına her kayıtta yeniden yazılır. Satış satırında kod elle yazılmaz; alış ve stok satırında satır seçilmezse elle yazılabilir, gelen e-faturadan (trebelge) gelen kod değiştirilemez ve DİİB'in aynı kodlu satırını seçer. Kod noktasız saklanır ve GİB'e öyle gider; insanlara yazılan metinlerde (notlar) `dotted_line_code` DİİB'deki biçimde gösterir (26206176013 → 26.2.06176.013).
- Bir DİİB'in kullanıldığı satış ve alış belgeleri, DİİB formunun Bağlantılar bölümünde görünür.

Yetki: Satış Yöneticisi ve Muhasebe Yöneticisi oluşturur ve onaylar; Satış, Satın Alma ve Muhasebe kullanıcıları görür.

#### License

MIT
