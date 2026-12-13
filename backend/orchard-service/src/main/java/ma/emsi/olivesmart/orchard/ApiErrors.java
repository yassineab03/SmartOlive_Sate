package ma.emsi.olivesmart.orchard;
import jakarta.validation.ConstraintViolationException;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.bind.*;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.dao.*;

class ApiFailure extends RuntimeException {
    final int status; final String code;
    ApiFailure(int status,String code,String message) { super(message);this.status=status;this.code=code; }
    static ApiFailure notFound() { return new ApiFailure(404,"not_found","Parcel not found"); }
    static ApiFailure invalid(String message) { return new ApiFailure(400,"invalid_request",message); }
    static ApiFailure conflict() { return new ApiFailure(409,"import_conflict","Source or record differs from the stored version"); }
}
@RestControllerAdvice
class ApiErrors {
    record Error(String code,String message) {}
    @ExceptionHandler(ApiFailure.class)
    ResponseEntity<Error> known(ApiFailure error) {
        return ResponseEntity.status(error.status).cacheControl(CacheControl.noStore()).body(new Error(error.code,error.getMessage()));
    }
    @ExceptionHandler({MethodArgumentNotValidException.class,ConstraintViolationException.class,
            MethodArgumentTypeMismatchException.class,MissingServletRequestParameterException.class,HttpMessageNotReadableException.class})
    ResponseEntity<Error> invalid(Exception ignored) {
        return known(ApiFailure.invalid("Invalid request body or parameters"));
    }
    @ExceptionHandler(DataIntegrityViolationException.class)
    ResponseEntity<Error> constraint(Exception ignored) { return known(ApiFailure.invalid("Invalid geometry or inconsistent record")); }
    @ExceptionHandler(DataAccessException.class)
    ResponseEntity<Error> unavailable(Exception ignored) {
        return known(new ApiFailure(503,"storage_unavailable","Storage temporarily unavailable"));
    }
}
