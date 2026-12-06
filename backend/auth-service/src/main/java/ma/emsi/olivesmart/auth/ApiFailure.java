package ma.emsi.olivesmart.auth;

class ApiFailure extends RuntimeException {
    final int status;
    final String code;
    ApiFailure(int status, String code, String message) {
        super(message); this.status = status; this.code = code;
    }
    static ApiFailure unauthorized() {
        return new ApiFailure(401, "invalid_credentials", "Invalid credentials or session");
    }
}
