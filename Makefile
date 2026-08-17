.PHONY: run test update-data report clean

PYTHON = python3

run:
	$(PYTHON) scripts/run.py

test:
	$(PYTHON) -m unittest discover -s tests

update-data:
	$(PYTHON) scripts/update_data.py

report:
	$(PYTHON) src/analyzer.py --location "Miami, FL" --radius 150 --html-report reports/miami_risk.html

clean:
	rm -rf __pycache__ src/__pycache__ scripts/__pycache__ tests/__pycache__ reports
