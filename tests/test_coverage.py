import pytest, coverage


class TestCoverage:
    def test_coverage_report(self):
        """Генерирует отчет о покрытии кода."""
        cov = coverage.Coverage(config_file='.coveragerc')
        cov.start()

        pytest.main([
            'tests/unit/',
            'tests/integration/',
            '-v',
            '--tb=short'
        ])

        cov.stop()
        cov.save()

        cov.report(show_missing=True)

        total_coverage = cov.html_report(directory='htmlcov')

        assert total_coverage >= 80.0
