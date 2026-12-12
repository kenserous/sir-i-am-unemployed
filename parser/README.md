# PDF resume parser

From the repository root, install the dependency and run the parser.

```powershell
python -m pip install -r parser/requirements.txt
python -m parser "path/to/resume.pdf"
```

The CLI writes `data/resume.json` under the repository root and prints the
same JSON. It creates the `data/` directory as needed and replaces the file
on each successful run. Python callers can use `from parser import parse_resume`
and pass a filename or `pathlib.Path`.

The result includes a best-effort name, emails and phone numbers from the
resume header, links, text grouped under recognized section headings, and the
full extracted text. A missing name is represented by `null`. Missing contact
details are empty lists. The address is a four-element array in the order
street address, city, state, postcode. It recognizes Australian addresses in
the header and uses `null` for missing components. Postcodes are strings.
Section recognition uses common English headings, including Leadership &
Activities and inline Certifications labels.

Files need a `.pdf` extension (case-insensitive) and a PDF header. Image-only
scans require OCR before parsing. Encrypted PDFs are unsupported. Reading
order and field detection depend on the PDF's layout.
