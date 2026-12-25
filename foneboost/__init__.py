"""FoneBoost: volume, equalizador e voz limpa para qualquer fone, com IA local."""
import os

# O NumPy reservaria uns 230 MB por processo para contas em vários núcleos, que o app não faz.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

from . import caminhos  # noqa: F401  (deixa as bibliotecas de libs/ disponíveis)

__version__ = "1.5.0"
