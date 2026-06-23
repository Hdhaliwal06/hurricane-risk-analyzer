.PHONY: run test clean

run:
	python3 scripts/run.py

test:
	python3 src/analyzer.py data/sample_hurricanes.csv 25.7617 -80.1918 150

clean:
	rm -rf __pycache__ src/__pycache__ scripts/__pycache__
