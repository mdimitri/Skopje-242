"""Optional compiled frame loops. The Python paths remain available for other ABIs and comparison."""
import os

kernels = None
if os.environ.get("SK242_NATIVE", "1") != "0":
    try:
        import _frame as kernels
    except ImportError:
        pass
