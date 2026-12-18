# modelo/ — roma-fractal

- Modelfile.roma-fractal: v1, fusión sistema/parámetros sobre
  llama3.2:3b. Es la identidad adoptada.
- Modelfile.roma-fractal-2/3/4: adaptadores QLoRA, calificados y
  NO adoptados (10/20 y 7/20 contra base 15/20).
- dataset_roma*.jsonl: datasets sellados por versión con hash en el
  reporte. El banco del Auditor vive separado y no viaja junto al
  dataset (anti-contaminación ambos sentidos).
- entrenar_roma.py: pipeline QLoRA reproducible en la Kali.
