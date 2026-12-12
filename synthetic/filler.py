"""Dolgu (filler) metin üretici.

Amaç: sentetik dokümanları gerçek politika dokümanlarına benzer uzunluğa
ve yapıya getirmek (Amaç / Kapsam / Yürürlük gibi bölümler, bölümler arası
genel cümleler). Böylece parçalama ve arama gerçek bir "samanlıkta iğne"
durumuyla sınanır.

KURALLAR (tests/test_filler.py bunları zorlar):
  1. Dolguda rakam yok: sayı içeren her cümle bir "gerçek" olurdu.
  2. Dolguda eval cevap anahtarı kelimeleri yok (ör. "Maslak", "stok").
  3. Aynı girdi her zaman aynı çıktıyı verir (deterministik).
"""
import random

PARAGRAPHS = {
    "tr": [
        "Bu başlık altındaki kurallar, çalışanların işlerini düzenli ve öngörülebilir biçimde yürütmesini amaçlar. Kuralların uygulanmasında tutarlılık esastır; benzer durumlar benzer şekilde ele alınır. Belirsiz kalan noktalarda ilgili yöneticiye danışılması beklenir.",
        "Uygulamada karşılaşılan olağan dışı durumlar, yazılı olarak ilgili birime bildirilir. Bildirimler kayıt altına alınır ve değerlendirme sürecinde dikkate alınır. Aynı konuda tekrar eden başvurularda önceki kararlar referans alınır.",
        "Çalışanlar bu başlıktaki düzenlemeleri işe başlarken ve değişiklik olduğunda ilgili kanallardan öğrenir. Düzenlemelere ilişkin sorular birim yetkililerine iletilebilir. Gerekli görülen hâllerde bilgilendirme toplantıları yapılır.",
        "Bu bölümdeki uygulamalar, şirketin genel ilkeleri ve yürürlükteki mevzuat çerçevesinde yorumlanır. Uygulama farklılıkları ortaya çıktığında ilgili birimler ortak bir yaklaşım belirler. Yorum farklarının giderilmesi için gerekirse yazılı açıklama yayımlanır.",
        "Süreçlerin şeffaf yürütülmesi için kararların gerekçeleri kayıt altında tutulur. Çalışanlar kendi başvurularının durumunu ilgili birimden öğrenebilir. Süreç boyunca kişisel bilgilerin gizliliğine özen gösterilir.",
        "Bu düzenlemenin etkinliği zaman zaman gözden geçirilir. Geri bildirimler değerlendirilerek iyileştirme önerileri hazırlanır. Yapılan değişiklikler ilgili çalışanlara duyurulur.",
    ],
    "en": [
        "The rules under this heading aim to help employees carry out their work in an orderly and predictable way. Consistency matters when applying them, and similar situations are handled in a similar manner. Where something is unclear, employees are expected to consult the relevant manager.",
        "Unusual situations encountered in practice are reported in writing to the responsible team. Reports are recorded and taken into account during the review. For repeated requests on the same matter, earlier decisions are used as a reference.",
        "Employees learn about the arrangements in this section when they join and whenever something changes. Questions about them can be sent to the responsible team. Briefing sessions are held when they are considered necessary.",
        "The practices in this section are interpreted within the company's general principles and the applicable legislation. When differences in application appear, the teams involved agree on a common approach. A written clarification is published if needed to resolve differences of interpretation.",
        "To keep processes transparent, the reasons behind decisions are kept on record. Employees can ask the responsible team about the status of their own requests. Personal information is handled with care throughout the process.",
        "The effectiveness of this arrangement is reviewed from time to time. Feedback is evaluated and improvement proposals are prepared. Changes that are made are announced to the employees concerned.",
    ],
}

INTRO = {
    "tr": [
        ("Amaç", [
            "Bu doküman, {title} konusundaki şirket uygulamalarını çalışanlara açık ve anlaşılır biçimde aktarmak amacıyla hazırlanmıştır. Düzenleme, ilgili süreçlerin her çalışan için aynı ilkelere göre yürütülmesini hedefler.",
            "Bu doküman, {title} alanındaki kuralları tek bir yerde toplar. Amaç, çalışanların ihtiyaç duyduğu bilgiye hızlı ve tutarlı biçimde ulaşmasını sağlamaktır.",
        ]),
        ("Kapsam", [
            "Bu doküman, {title} ile ilgili temel kuralları ve sorumlulukları özetler. Ayrıntılı uygulama adımları ilgili birimler tarafından ayrıca duyurulabilir.",
            "Burada yer alan düzenlemeler {title} konusunun ana hatlarını kapsar. Konuya ilişkin özel durumlar için ilgili birimle iletişime geçilmelidir.",
        ]),
    ],
    "en": [
        ("Purpose", [
            "This document has been prepared to present the company's practices on {title} to employees in a clear and understandable way. The arrangement aims to ensure that the related processes follow the same principles for every employee.",
            "This document brings together the rules on {title} in one place. Its purpose is to help employees reach the information they need quickly and consistently.",
        ]),
        ("Scope", [
            "This document summarises the basic rules and responsibilities related to {title}. Detailed implementation steps may be announced separately by the responsible teams.",
            "The arrangements here cover the main outline of {title}. For special cases, employees should contact the responsible team.",
        ]),
    ],
}

CLOSING = {
    "tr": [
        ("Yürürlük ve Güncelleme", [
            "Bu doküman yayımlandığı tarihten itibaren yürürlüktedir. İçerik gerektiğinde güncellenir ve güncel sürüm şirket içi paylaşım alanında yer alır.",
            "Doküman yayımlandığı andan itibaren geçerlidir. Güncellemeler yapıldığında en son sürüm şirket içi paylaşım alanına konur.",
        ]),
    ],
    "en": [
        ("Effective Date and Updates", [
            "This document is in force from the date it is published. The content is updated when necessary, and the current version is kept in the internal shared area.",
            "The document is valid from the moment it is published. When updates are made, the latest version is placed in the internal shared area.",
        ]),
    ],
}


def _pick(pool: list[str], *key: str) -> str:
    # Random("metin") aynı metin için her çalıştırmada aynı sayıyı üretir.
    # Python'un hash() fonksiyonu böyle değildir: her çalıştırmada değişir.
    return random.Random("|".join(key)).choice(pool)


def filler_paragraph(title: str, heading: str, slot: str, language: str = "tr") -> str:
    return _pick(PARAGRAPHS[language], title, heading, slot)


def _render(sections: dict, title: str, language: str) -> list[tuple[str, str]]:
    return [
        (heading, _pick(templates, title, heading).format(title=title))
        for heading, templates in sections[language]
    ]


def intro_sections(title: str, language: str = "tr") -> list[tuple[str, str]]:
    return _render(INTRO, title, language)


def closing_sections(title: str, language: str = "tr") -> list[tuple[str, str]]:
    return _render(CLOSING, title, language)