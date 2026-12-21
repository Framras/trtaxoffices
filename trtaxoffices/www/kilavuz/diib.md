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

## DİİB satırları

DİİB formundaki **Satırlar** tablosu. Her satır DİİB'deki bir madde tanımıdır ve yalnız o DİİB için geçerlidir; ürünlere (Item) bağlı değildir, kalem kartında DİİB bilgisi tutulmaz.

| Alan | Açıklama |
| --- | --- |
| **Satır Kodu** | 11 rakam: DİİB'de `26.2.06176.013` yazan kod `26206176013` olarak saklanır. Bir DİİB'de aynı kod bir kez olur. Koddaki yıl ve sayı (`26`, `06176`) Belge No ile (`2026/D1-06176`) uyuşmuyorsa kaydederken uyarı çıkar; kayıt engellenmez |
| **DİİB Tanım** | DİİB'deki madde adı; faturada ve 702 notunda yazılır |
| GTİP, Miktar, Birim | Bilgi için |

DİİB onaylandıktan sonra da satırlar eklenip düzeltilebilir (Md.19): **Güncelle** ile kaydedilir. Belge satırlarında seçilmiş bir DİİB satırı silinemez.

## Belgelerde DİİB

Belge satırında önce **DİİB**, sonra o DİİB'in satırlarından biri (**DİİB Satırı**) seçilir; listede satır kodu ve DİİB Tanım görünür, koda ya da tanıma göre aranabilir. Seçilen satırın kodu (**DİİB Satır Kodu**) ve **DİİB Tanım** belge satırına gelir. DİİB değişince seçilen satır boşalır.

| Belge | Seçilebilen DİİB | Satır kodu |
| --- | --- | --- |
| Teklif, Satış Siparişi, İrsaliye, Satış Faturası | Müşterinin onaylı DİİB'leri | Yalnız seçilen DİİB satırından gelir, elle yazılmaz. Satır seçilmezse boş kalır |
| Satın Alma Siparişi, Alış İrsaliyesi, Alış Faturası | Şirketin onaylı DİİB'leri | Seçilen DİİB satırından gelir; satır seçilmezse elle yazılabilir. Gelen e-Faturadan gelen kod değiştirilemez ve DİİB'in aynı kodlu satırını kendisi seçer |
| Stok Hareketi, Malzeme Talebi, Toplama Listesi | Herhangi bir onaylı DİİB (isteğe bağlı) | Seçilen DİİB satırından gelir; satır seçilmezse elle yazılabilir |

**Belgeden belgeye teslim:** malı kendi DİİB'imiz kapsamında ürettiysek ve DİİB sahibi bir müşteriye yurt içinde satıyorsak, satış belgelerinin satırında müşterinin DİİB'inden sonra **Satıcı DİİB'i** (şirketimizin onaylı DİİB'i) ve **Satıcı DİİB Satırı** da seçilir; **Satıcı DİİB Satır Kodu** oradan gelir, elle yazılmaz. Alanlar satırda müşterinin DİİB'i seçilince görünür. Kendi DİİB'imiz yoksa ya da mal onun kapsamında değilse boş bırakılır.

Alanlar her belgede aynı adlıdır; siparişten faturaya taşınır. DİİB'de bir satırın kodu ya da tanımı düzeltilirse belge satırı bir sonraki kayıtta yenisini alır.

## NACE faaliyet kodları (TR NACE)

Kaynak: TÜİK Sınıflama Sunucusu, **NACE Rev.2.1-Altılı** (ulusal sınıflama). Liste uygulamayla gelir; her güncellemeden sonra arka planda yüklenir.

- Her sürümün kodları ayrı kayıttır (örn. `2026:25.11.06`). Yeni sürüm eski kodları silmez ve değiştirmez; eski sürümün kodları **Standart Dışı** olur ve seçim listelerinde çıkmaz. Eski kodla kaydedilmiş belgeler olduğu gibi kalır.
- Eski bir kodun yeni karşılıkları (TÜİK dönüşüm tablosu) kodun **Yeni Kodlar** bölümünde görünür: bire bir, bölünen ya da birleşen.
- **Devre Dışı** kullanıcınındır: işaretlenen kod seçim listelerinde çıkmaz; güncellemeler bu işarete dokunmaz.
- Kod eklenemez, silinemez; yalnız Devre Dışı değiştirilebilir.
