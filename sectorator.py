from json import load as jload
import spacy
import re


class MedSectorator:
    def __init__(self, model: str = "ru_core_news_lg"):
        self.nlp = spacy.load(model)
        self.nlp.add_pipe("sentencizer")

        with open("sec_headers.json", 'r') as headers:
            self.section_headers = jload(headers)

        with open("hist_subsects.json", 'r') as history:
            self.history_subsections = jload(history)

    def parse(self, raw_text: str) -> dict:
        sections = self._find_sections(raw_text, self.section_headers)

        structured = {}

        if "complaints" in sections:
            structured["complaints"] = self._extract_complaints(sections["complaints"]["text"])

        if "history" in sections:
            structured["history"] = self._parse_history_section(sections["history"]["text"])

        if "objective" in sections:
            obj_text = sections["objective"]["text"]
            structured["objective"] = {
                "blood_pressure": self._extract_blood_pressure(obj_text),
                "respiratory_rate": self._extract_respiratory_rate(obj_text),
                "heart_rate": self._extract_heart_rate(obj_text),
                "temperature": self._extract_temperature(obj_text),
                "anthropometry": self._extract_height_weight(obj_text),
                "spo2": self._extract_spo2(obj_text),
            }

        return structured

    def _find_sections(self, text: str, headers_dict: dict) -> dict:
        sections = {}
        lines = text.split('\n')
        current_section = None

        header_to_key = {}
        for key, phrases in headers_dict.items():
            for phrase in phrases:
                header_to_key[phrase.lower()] = key

        all_phrases = sorted(header_to_key.keys(), key=len, reverse=True)

        for i, line in enumerate(lines):
            line_stripped = line.strip()
            if not line_stripped:
                continue

            matched = False
            for phrase in all_phrases:
                if phrase in line_stripped.lower():
                    current_section = header_to_key[phrase]
                    if current_section not in sections:
                        sections[current_section] = {"start_line": i, "text": ""}

                    phrase_pos = line_stripped.lower().find(phrase)
                    rest_of_line = line_stripped[phrase_pos + len(phrase):].strip()
                    if rest_of_line.startswith(':') or rest_of_line.startswith('–'):
                        rest_of_line = rest_of_line[1:].strip()

                    if rest_of_line:
                        sections[current_section]["text"] += rest_of_line + "\n"
                    matched = True
                    break

            if current_section and not matched:
                sections[current_section]["text"] += line_stripped + "\n"

        return sections

    def _extract_complaints(self, text: str) -> list:
        if not text.strip():
            return []

        text = re.sub(r'^\s*на\s+', '', text.strip(), flags=re.IGNORECASE)

        text = re.sub(r'\s+', ' ', text)

        parts = re.split(r'[;,]+', text)

        complaints = []
        for part in parts:
            part = part.strip()
            part = re.sub(r'^на\s+', '', part, flags=re.IGNORECASE)
            if part and len(part) > 3:
                complaints.append(part)

        return complaints

    def _parse_history_section(self, text: str) -> dict:
        doc = self.nlp(text)
        result = {key: [] for key in self.history_subsections}

        for sent in doc.sents:
            sent_text = sent.text.lower()
            for subsec, keywords in self.history_subsections.items():
                if any(kw in sent_text for kw in keywords):
                    result[subsec].append(sent.text)

        return result

    def _extract_blood_pressure(self, text: str):
        pattern = r"(\d{2,3})[/\\](\d{2,3})"
        matches = re.findall(pattern, text)
        return [{"systolic": int(m[0]), "diastolic": int(m[1])} for m in matches]

    def _extract_respiratory_rate(self, text: str) -> list:
        norm_text = re.sub(r'\s+', ' ', text.lower())

        patterns = [
            r'(?:чр|чд|rr|частота\s+дыхания|дыхание)\s*[:\-–=]?\s*(\d{1,2})',
            r'(\d{1,2})\s*(?:в\s+мин|/мин|уд/мин|дыханий?|дых\.?)'
        ]

        rates = []
        for pattern in patterns:
            matches = re.findall(pattern, norm_text)
            for match in matches:
                try:
                    rate = int(match)
                    if 6 <= rate <= 60:
                        rates.append({"rate": rate})
                except ValueError:
                    continue

        unique_rates = []
        seen = set()
        for r in rates:
            if r["rate"] not in seen:
                unique_rates.append(r)
                seen.add(r["rate"])

        return unique_rates

    def _extract_heart_rate(self, text: str) -> list:
        norm_text = re.sub(r'\s+', ' ', text.lower())
        patterns = [
            r'(?:чсс|пульс|hr)\s*[:\-–=]?\s*(\d{2,3})',
            r'(\d{2,3})\s*(?:уд/мин|ударов? в мин|bpm)'
        ]
        rates = []
        for pattern in patterns:
            for match in re.findall(pattern, norm_text):
                try:
                    hr = int(match)
                    if 30 <= hr <= 200:
                        rates.append({"bpm": hr})
                except ValueError:
                    continue
        seen = set()
        unique = []
        for r in rates:
            if r["bpm"] not in seen:
                unique.append(r)
                seen.add(r["bpm"])
        return unique

    def _extract_temperature(self, text: str) -> list:
        norm_text = re.sub(r'\s+', ' ', text.lower())
        pattern = r'(?:t|температура|temp)\s*(?:тела\s*)?[:\-–=]?\s*([34]\d[.,]?\d?)'
        matches = re.findall(pattern, norm_text)
        temps = []
        for m in matches:
            try:
                temp = float(m.replace(',', '.'))
                if 34.0 <= temp <= 42.0:
                    temps.append({"celsius": temp})
            except ValueError:
                continue
        return temps

    def _extract_height_weight(self, text: str) -> dict:
        norm_text = re.sub(r'\s+', ' ', text.lower())
        result = {}

        height_match = re.search(r'(?:рост|height)\s*[:\-–=]?\s*(\d{2,3})\s*(?:см|cm)', norm_text)
        if height_match:
            h = int(height_match.group(1))
            if 100 <= h <= 250:
                result["height_cm"] = h

        weight_match = re.search(r'(?:вес|масса тела|weight)\s*[:\-–=]?\s*(\d{2,3})\s*(?:кг|kg)', norm_text)
        if weight_match:
            w = int(weight_match.group(1))
            if 30 <= w <= 300:
                result["weight_kg"] = w

        return result

    def _extract_spo2(self, text: str) -> list:
        norm_text = re.sub(r'\s+', ' ', text.lower())
        pattern = r'(?:spo2|насыщение кислородом|o2sat)\s*[:\-–=]?\s*(\d{2,3})\s*%'
        matches = re.findall(pattern, norm_text)
        spo2_vals = []
        for m in matches:
            val = int(m)
            if 70 <= val <= 100:
                spo2_vals.append({"percentage": val})
        return spo2_vals