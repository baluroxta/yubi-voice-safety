.PHONY: run test benchmark build-frontend docker-run

run:
	python run.py

test:
	python -m pytest -v -s

benchmark:
	python -m benchmarks.benchmark_runner

build-frontend:
	cd frontend && npm ci && npm run build

docker-run:
	docker build -t yubi-voice-safety . && docker run --rm -p 8000:8000 yubi-voice-safety
