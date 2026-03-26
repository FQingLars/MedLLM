from docx import Document
import pdfplumber as pdf
from pathlib import Path
import os
from string import punctuation
import subprocess


class Parser:
    def __init__(self, input_folder: Path = Path('temp'), output_folder: Path = Path('docs')):
        if input_folder.is_file() or output_folder.is_file():
            raise NotADirectoryError("Enter the valid folder name.")

        self.input = input_folder
        self.output = output_folder

        self.input.mkdir(parents=True, exist_ok=True)
        self.output.mkdir(parents=True, exist_ok=True)

    def _get_file_expansion(self, filename) -> str:
        return Path(filename).suffix.lower().lstrip('.')

    def _parse_raw(self):
        for file in os.listdir(self.input):
            exp = self._get_file_expansion(file)
            ipath = os.path.join(self.input, file)

            match exp:
                case "docx":
                    docx = Document(ipath)

                    raw = []
                    for par in docx.paragraphs:
                        if par.text != '':
                            raw.append(par.text)
                    raw = '\n'.join(raw)

                    for ch in punctuation:
                        raw = raw.replace(ch, ' ')
                    raw = raw.replace('\xa0', ' ')
                    yield raw, file

                case "pdf":
                    raw = ""

                    with pdf.open(ipath) as f:
                        for page in f.pages:
                            text = page.extract_text()

                            if text:
                                raw+=text+'\n\n'
                    yield raw, file

                case "doc":
                    ipath = self._doc_to_docx(ipath)
                    doc = Document(ipath)

                    raw = []
                    for par in doc.paragraphs:
                        if par.text != '':
                            raw.append(par.text)
                    raw = '\n'.join(raw)

                    for ch in punctuation:
                        raw = raw.replace(ch, ' ')
                    raw = raw.replace('\xa0', ' ')
                    yield raw, file

    def convert(self):
        for raw_text, filename in self._parse_raw():
            output_path = os.path.join(self.output, filename.replace('.docx', '.txt').replace('.pdf', '.txt'))

            with open(output_path, 'w+', encoding='UTF-8') as f:
                f.write(raw_text)

    def doc_to_docx(self, input_path):
        subprocess.run([
            'lowriter', '--headless', '--convert-to', 'docx',
            input_path, '--outdir', 'temp/'
        ], check=True)
        subprocess.run(['rm', input_path], check=True)
        return input_path.replace(" ", "") + 'x'