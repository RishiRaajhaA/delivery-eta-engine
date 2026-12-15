"""Complete reproducible pipeline using frozen artifacts; no model fitting or sealed scoring."""
import subprocess
import sys


def main():
    commands = [
        ['-m', 'scripts.prepare_integration'],
        ['-m', 'scripts.export_predictions'],
        ['-m', 'scripts.predict_sealed'],
        ['-m', 'module_3_evaluation.run_evaluation'],
        ['-m', 'scripts.verify_integration'],
        ['-m', 'pytest', 'module_1_ml/tests', 'module_2_backend/tests', 'module_3_evaluation/tests', 'tests', '-q'],
    ]
    for command in commands:
        subprocess.run([sys.executable, *command], check=True)


if __name__ == '__main__':
    main()
