class BusinessError(Exception):
    """可由接口主动 raise，在应用工厂中统一捕获并转为 JSON fail 响应。"""

    def __init__(self, message: str, code: int = 400):
        super().__init__(message)
        self.message = message
        self.code = code
