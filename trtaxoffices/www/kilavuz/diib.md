# Dahilde İşleme İzin Belgesi (DİİB) ve NACE

DİİB'in ERPNext'te nasıl tanımlandığı ve belgelerde nasıl kullanıldığı. Dayanak: Dahilde İşleme Rejimi Tebliği (2006/12).

## DİİB (TR DIIB)

Bir DİİB, ya müşterimizin (Customer) ya da kendi şirketimizin (Company) belgesidir.

| Alan | Açıklama |
| --- | --- |
| **Belge No** | Bakanlığın verdiği numara, örn. `2026/D1-06176`. Aynı numara ikinci kez kaydedilemez |
| **Belge Tarihi** | Zorunlu |
| **Firma Ünvanı**, **Vergi Dairesi**, **Vergi No** | Seçilen müşteriden ya da şirketten gelir; burada değiştirilmez |
| **Adres** | Sahibin birincil adresi gelir; yalnız sahibin adreslerinden biri seçilebilir |
| **Sektör** | İsteğe bağlı. TÜİK NACE listesinin bir **bölümü** (2 haneli kod), Bakanlığın DİİB listesindeki gibi |
| **Öngörülen İhracat / İthalat ($)** | Yalnız şirketimizin DİİB'inde görünür ve zorunludur |

## DİİB satırları (TR DIIB Line)

Her satır DİİB'deki bir kalem tanımıdır ve yalnız o DİİB için geçerlidir. Kalem kartında (Item) DİİB bilgisi tutulmaz.

| Alan | Açıklama |
| --- | --- |
| **Satır Kodu** | 11 rakam: DİİB'de `26.2.06176.013` yazan kod `26206176013` olarak saklanır. Bir DİİB'de aynı kod bir kez olur |
| **DİİB Tanım** | DİİB'deki madde adı; faturada ve 702 notunda yazılır |
| **Kalemler** | Bu satırın kapsadığı kendi kalemlerimiz; birden çok seçilebilir. Bir kalem bir DİİB'de yalnız bir satırda olabilir |
| GTİP, Miktar, Birim | Bilgi için |

Satırlar DİİB'in **Bağlantılar** bölümünde listelenir ve oradan eklenir. DİİB onaylandıktan sonra da düzeltilebilir (Md.19); iptal edilmiş DİİB'in satırı değiştirilemez.

## Belgelerde DİİB

Belge satırında **DİİB** seçilince, satırdaki kaleme göre o DİİB'in satır kodu (**DİİB Satır Kodu**) ve **DİİB Tanım** gelir.

| Belge | Seçilebilen DİİB | Satır kodu |
| --- | --- | --- |
| Teklif, Satış Siparişi, İrsaliye, Satış Faturası | Müşterinin onaylı DİİB'leri | Yalnız DİİB'den gelir, elle yazılmaz. DİİB'de kalem yoksa boş kalır |
| Satın Alma Siparişi, Alış İrsaliyesi, Alış Faturası | Şirketin onaylı DİİB'leri | DİİB'den gelir; DİİB'de kalem yoksa elle yazılabilir. Gelen e-Faturadan gelen kod değiştirilemez |
| Stok Hareketi, Malzeme Talebi, Toplama Listesi | Herhangi bir onaylı DİİB (isteğe bağlı) | DİİB'den gelir; DİİB'de kalem yoksa elle yazılabilir |

Aynı kalem bir belgede birden çok satırda olabilir; her satır kendi DİİB'ine göre doldurulur.

## NACE faaliyet kodları (TR NACE)

Kaynak: TÜİK Sınıflama Sunucusu, **NACE Rev.2.1-Altılı** (ulusal sınıflama). Liste uygulamayla gelir; her güncellemeden sonra arka planda yüklenir.

- Her sürümün kodları ayrı kayıttır (örn. `2026:25.11.06`). Yeni sürüm eski kodları silmez ve değiştirmez; eski sürümün kodları **Standart Dışı** olur ve seçim listelerinde çıkmaz. Eski kodla kaydedilmiş belgeler olduğu gibi kalır.
- Eski bir kodun yeni karşılıkları (TÜİK dönüşüm tablosu) kodun **Yeni Kodlar** bölümünde görünür: bire bir, bölünen ya da birleşen.
- **Devre Dışı** kullanıcınındır: işaretlenen kod seçim listelerinde çıkmaz; güncellemeler bu işarete dokunmaz.
- Kod eklenemez, silinemez; yalnız Devre Dışı değiştirilebilir.
