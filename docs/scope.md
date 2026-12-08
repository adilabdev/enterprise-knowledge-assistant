# Kapsam (v1) - TASLAK, itiraz et ve degistir

Sirket: kurgusal (adi birlikte secilecek). Dil: Turkce ve Ingilizce. Format: PDF, DOCX, Markdown.
Olcek: 100-500 dokuman, 10-20 kullanici. Butce: 0.

## Yetki ve gizlilik (iki AYRI alan)
- department: kim gorebilir? (hr, it, finance, all)
- sensitivity: nereye gidebilir? public -> dis LLM olabilir; confidential -> yalnizca yerel LLM
- Cevaba giren parcalardan biri bile confidential ise istek yerel LLM'e gider.
- Kisisel kayit verileri (ad, e-posta, parola ozeti) vektor veritabanina ve LLM'e girmez.

## Ilk surumde yok
OCR, WhatsApp/Telegram, React arayuz, model egitimi (fine-tuning), Kubernetes.
