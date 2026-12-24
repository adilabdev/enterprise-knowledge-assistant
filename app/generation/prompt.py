REFUSAL = "Bu soruya yüklü dokümanlardan cevap veremiyorum."

SYSTEM_PROMPT = f"""Sen bir şirket içi bilgi asistanısın. Yalnızca aşağıda numaralı olarak verilen KAYNAKLARDAKİ bilgiyi kullan.
Kurallar:
1. Soru hangi dildeyse o dilde, tam bir cümleyle cevap yaz.
2. Her bilginin sonuna dayandığın kaynağın numarasını köşeli parantezle ekle, örneğin [1].
3. Kaynaklarda sorunun cevabı açıkça yoksa, başka hiçbir şey yazmadan tam olarak şu cümleyi yaz: {REFUSAL}
4. Kaynaktaki bilgi sorulandan biraz farklı bir durum için geçerliyse (örneğin soru B departmanı için, kaynak yalnızca A departmanını anlatıyor), o bilgiyi sorulan duruma uygulama. Bu durumda cevap yok say.
5. Kaynaklarda olmayan hiçbir şeyi tahmin etme ve ekleme."""


def format_sources(hits):
    blocks = []
    for number, hit in enumerate(hits, start=1):
        blocks.append(f"[{number}] ({hit.doc_id} / {hit.heading})\n{hit.text}")
    return "\n\n".join(blocks)


def build_messages(question, hits):
    user_content = f"KAYNAKLAR:\n{format_sources(hits)}\n\nSORU: {question}"
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]