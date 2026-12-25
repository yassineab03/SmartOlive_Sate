package ma.emsi.olivesmart.analysis;

import jakarta.validation.ConstraintViolationException;
import org.springframework.dao.DataAccessException;
import org.springframework.http.*;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

class ApiFailure extends RuntimeException {
    final int status; final String code;
    ApiFailure(int status, String code, String message) { super(message); this.status=status; this.code=code; }
    static ApiFailure missing() { return new ApiFailure(404,"not_found","Parcel or forecast not found"); }
    static ApiFailure invalid() { return new ApiFailure(400,"invalid_request","Invalid request body or parameters"); }
    static ApiFailure conflict() { return new ApiFailure(409,"idempotency_conflict","requestId already used for another parcel or target month"); }
    static ApiFailure unavailable(String upstream) { return new ApiFailure(503,"upstream_unavailable",upstream+" temporarily unavailable"); }
    static ApiFailure malformed(String upstream) { return new ApiFailure(502,"upstream_invalid_response",upstream+" returned an incompatible response"); }
    static ApiFailure insufficient() { return new ApiFailure(422,"insufficient_observations","Six consecutive accepted completed months with valid measurements and acquisition dates are required"); }
}

@RestControllerAdvice
class ApiErrors {
    record Error(String code, String message) {}
    @ExceptionHandler(ApiFailure.class)
    ResponseEntity<Error> known(ApiFailure e) {
        return ResponseEntity.status(e.status).cacheControl(CacheControl.noStore()).body(new Error(e.code,e.getMessage()));
    }
    @ExceptionHandler({MethodArgumentNotValidException.class,ConstraintViolationException.class,
        MethodArgumentTypeMismatchException.class,MissingServletRequestParameterException.class,HttpMessageNotReadableException.class})
    ResponseEntity<Error> invalid(Exception e) { return known(ApiFailure.invalid()); }
    @ExceptionHandler(DataAccessException.class)
    ResponseEntity<Error> storage(Exception e) { return known(new ApiFailure(503,"storage_unavailable","Storage temporarily unavailable")); }
}
