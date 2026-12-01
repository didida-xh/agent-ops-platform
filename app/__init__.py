"""应用包初始化。

在导入业务模块前屏蔽两类无关警告：
1. urllib3 在 macOS 自带 LibreSSL 上的 NotOpenSSLWarning
2. langchain_core 的 allowed_objects PendingDeprecationWarning

注意顺序：langchain_core 导入时会重置告警过滤顺序，
因此先预导入，再重新把过滤器插到最前面。
"""

import warnings

warnings.filterwarnings("ignore", message=".*OpenSSL.*")

import langchain_core  # noqa: E402,F401  预导入以固定过滤顺序

warnings.filterwarnings("ignore", message=".*OpenSSL.*")
warnings.filterwarnings("ignore", message=".*allowed_objects.*")
