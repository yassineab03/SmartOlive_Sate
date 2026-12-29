package ma.emsi.olivesmart.auth;

import org.springframework.http.*;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.converter.HttpMessageNotReadableException;
import jakarta.validation.ConstraintViolationException;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.bind.MissingServletRequestParameterException;

@RestControllerAdvice
class ApiErrors {
    record Error(String code,String message) {}
    @ExceptionHandler(ApiFailure.class)
    ResponseEntity<Error> failure(ApiFailure failure) {
        var response=ResponseEntity.status(failure.status).cacheControl(CacheControl.noStore());
        if (failure.status==429) response.header("Retry-After","60");
        if (failure.status==401) response.header("WWW-Authenticate","Bearer");
        return response.body(new Error(failure.code,failure.getMessage()));
    }
    @ExceptionHandler({MethodArgumentNotValidException.class,HttpMessageNotReadableException.class,
            ConstraintViolationException.class,MethodArgumentTypeMismatchException.class,MissingServletRequestParameterException.class})
    ResponseEntity<Error> badInput(Exception ignored) {
        return ResponseEntity.badRequest().cacheControl(CacheControl.noStore())
                .body(new Error("invalid_request","Invalid request body or fields"));
    }
}
