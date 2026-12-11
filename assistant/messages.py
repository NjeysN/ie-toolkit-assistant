"""Fixed texts for questions, refusals and the template explanation, in Turkish and English.

Questions are written in code, not by the model, so they are always correct and testable.
"""

ASK = {
    "no_jobs": {
        "tr": "Hangi işleri sıralamamı istersiniz? Her iş için adını ve süresini yazın (ve varsa teslim tarihini).",
        "en": "Which jobs should I sequence? Give each job a name and its processing time (and its due date, if any).",
    },
    "duplicate_ids": {
        "tr": "Bazı işlerin adı aynı ya da boş: {jobs}. Her işe farklı bir ad verebilir misiniz?",
        "en": "Some jobs share a name or have none: {jobs}. Could you give each job a different name?",
    },
    "missing_processing_time": {
        "tr": "Şu işlerin süresini yazmadınız: {jobs}. Her biri ne kadar sürüyor?",
        "en": "I don't have a processing time for: {jobs}. How long does each one take?",
    },
    "missing_due_date": {
        "tr": "Bu hedef için teslim tarihleri gerekiyor. Şu işlerin teslim tarihi eksik: {jobs}.",
        "en": "This goal needs due dates. These jobs don't have one: {jobs}.",
    },
    "missing_weight": {
        "tr": "Ağırlıklı sıralama için her işin önem ağırlığı gerekiyor. Eksik olanlar: {jobs}.",
        "en": "Weighted sequencing needs an importance weight for every job. Missing for: {jobs}.",
    },
    "invalid_values": {
        "tr": "Şu işlerde geçersiz bir değer var (negatif süre/tarih ya da sıfır/negatif ağırlık): {jobs}. Düzeltebilir misiniz?",
        "en": "These jobs have an invalid value (a negative time or date, or a zero/negative weight): {jobs}. Could you correct it?",
    },
    "unknown_objective_single": {
        "tr": "Neyi en iyilemek istiyorsunuz? Örneğin: işlerin ortalama bitiş süresini kısaltmak, en büyük gecikmeyi azaltmak, "
              "geç kalan iş sayısını en aza indirmek ya da önemli işleri öne almak (ağırlıklı).",
        "en": "What would you like to optimize? For example: finish jobs sooner on average, reduce the worst lateness, "
              "have as few late jobs as possible, or put important jobs first (weighted).",
    },
    "unknown_objective_flow_shop": {
        "tr": "Tüm işlerin en kısa sürede bitmesini (toplam tamamlanma süresi) mi istiyorsunuz?",
        "en": "Do you want all jobs finished as early as possible (shortest makespan)?",
    },
    "flow_shop_only_makespan": {
        "tr": "Birden çok makineli akış tipi atölyede yalnızca tüm işlerin bitiş süresini (makespan) en aza indirebiliyorum. Bu hedefle devam edeyim mi?",
        "en": "For jobs going through several machines, I can only minimize the time to finish all jobs (makespan). Shall I continue with that goal?",
    },
    "missing_machine_times": {
        "tr": "Şu işlerin makine sürelerini yazmadınız: {jobs}. Her makinedeki süreleri sırayla verebilir misiniz?",
        "en": "I don't have machine times for: {jobs}. Could you give the time on each machine, in order?",
    },
    "machine_count_mismatch": {
        "tr": "İşlerin makine sayıları birbirini tutmuyor. Her iş aynı makinelerden aynı sırayla mı geçiyor? Lütfen her iş için tüm makine sürelerini yazın.",
        "en": "The jobs don't have the same number of machine times. Do all jobs go through the same machines in the same order? Please give every machine time for each job.",
    },
    "single_machine_in_flow_shop": {
        "tr": "Her işin yalnızca bir makine süresi var. Bu durumda tek makine problemi olarak çözebilirim: hedefiniz nedir?",
        "en": "Each job has only one machine time, so this is a single-machine problem. What is your goal?",
    },
}

REJECT = {
    "out_of_scope": {
        "tr": "Ben iş sıralama (çizelgeleme) problemlerine yardımcı oluyorum: tek makine (SPT, EDD, WSPT, Moore–Hodgson) ve "
              "akış tipi atölye (Johnson, CDS). İşlerinizi, sürelerini ve hedefinizi yazarsanız en iyi sırayı bulurum.",
        "en": "I help with job sequencing (scheduling) problems: single machine (SPT, EDD, WSPT, Moore–Hodgson) and flow shop "
              "(Johnson, CDS). Describe your jobs, their times and your goal, and I'll find the best order.",
    },
    "too_many_jobs": {
        "tr": "En fazla {max} işi sıralayabilirim.",
        "en": "I can sequence at most {max} jobs.",
    },
}

METHOD_NAMES = {
    "SPT": {"tr": "SPT (en kısa iş önce)", "en": "SPT (shortest processing time first)"},
    "EDD": {"tr": "EDD (en erken teslim tarihi önce)", "en": "EDD (earliest due date first)"},
    "WSPT": {"tr": "WSPT (ağırlıklı en kısa iş önce)", "en": "WSPT (weighted shortest processing time)"},
    "MooreHodgson": {"tr": "Moore–Hodgson", "en": "Moore–Hodgson"},
    "FCFS": {"tr": "verilen sıra", "en": "the given order"},
    "Johnson": {"tr": "Johnson kuralı", "en": "Johnson's rule"},
    "CDS": {"tr": "CDS sezgiseli", "en": "the CDS heuristic"},
}

WHY = {
    "SPT": {"tr": "Bu kural işlerin ortalama bitiş süresini en aza indirir.",
            "en": "This rule gives the lowest average completion time."},
    "EDD": {"tr": "Bu kural en büyük gecikmeyi en aza indirir.",
            "en": "This rule minimizes the worst lateness."},
    "WSPT": {"tr": "Bu kural ağırlıklı toplam bitiş süresini en aza indirir.",
             "en": "This rule minimizes the total weighted completion time."},
    "MooreHodgson": {"tr": "Bu yöntem geç kalan iş sayısını en aza indirir.",
                     "en": "This method gives the fewest late jobs."},
    "FCFS": {"tr": "Tek makinede iş sırası tüm işlerin bitiş süresini değiştirmez.",
             "en": "On a single machine, the order doesn't change when all jobs are finished."},
    "Johnson": {"tr": "İki makinede bu kural her zaman en kısa toplam süreyi verir.",
                "en": "On two machines this rule always gives the shortest total time."},
    "CDS": {"tr": "Üç ve daha fazla makinede bu sezgisel iyi bir sıra bulur, ancak en iyisini garanti etmez.",
            "en": "With three or more machines this heuristic finds a good order, but not always the best one."},
}


def fmt(x: float, lang: str) -> str:
    """12.5 → '12,5' in Turkish, '12.5' in English; whole numbers without decimals."""
    text = f"{round(x, 2):g}" if abs(x) < 1e15 else str(x)
    return text.replace(".", ",") if lang == "tr" else text


def ask_text(key: str, lang: str, details: dict) -> str:
    table = ASK.get(key) or REJECT[key]
    values = {k: ", ".join(v) if isinstance(v, list) else v for k, v in details.items()}
    return table[lang].format(**values)
