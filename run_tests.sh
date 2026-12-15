#!/usr/bin/env bash
# Runs the ORIGINAL suite and the FULL suite and saves the results in test_results/
set -u
mkdir -p test_results
echo "1/2 Original suite (tests/test_api.py)..."
python -m pytest tests/test_api.py -v 2>&1 | tee test_results/pytest_original_suite.txt | tail -4
echo "2/2 Full suite (all tests)..."
python -m pytest -v --junitxml=test_results/junit_full_suite.xml 2>&1 | tee test_results/pytest_full_suite.txt | tail -4
