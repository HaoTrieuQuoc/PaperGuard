"""PaperGuard Model 2 (LUKE-large): NER + RE + FACT for scientific papers.

Outputs per paper: ner.json, re.json, fact.json (schema pg-model2-luke-2.1),
compatible with the field names of the PaperGuard auto-labeling pipeline so
Model 3 can read either.
"""
__version__ = "2.2.0"
SCHEMA = "pg-model2-luke-2.1"
