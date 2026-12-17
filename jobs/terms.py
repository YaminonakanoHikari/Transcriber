import re


def apply_terms(text, terms):
    """Заменяет слова и фразы по списку пар (как пишет модель, как правильно).

    Ищет целые слова без учёта регистра; сначала длинные фразы.
    """
    for wrong, right in sorted(terms, key=lambda t: -len(t[0])):
        pattern = re.compile(r"(?<!\w)" + re.escape(wrong) + r"(?!\w)", re.IGNORECASE)
        text = pattern.sub(lambda m: right, text)
    return text