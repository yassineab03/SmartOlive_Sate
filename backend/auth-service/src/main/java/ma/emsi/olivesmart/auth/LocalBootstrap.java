package ma.emsi.olivesmart.auth;

import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.*;
import org.springframework.transaction.support.TransactionTemplate;

@Configuration
@Profile("local")
class LocalBootstrap {
    @Bean ApplicationRunner seedLocalAdmin(AuthProperties properties,AccountRepository repository,
                                           AuthService service,TransactionTemplate transaction) {
        return args -> {
            if (!properties.bootstrap().enabled()) return;
            String email=AuthService.normalize(properties.bootstrap().email());
            if (repository.byEmail(email).isPresent()) return; // Never reset credentials at restart.
            String password=properties.bootstrap().password();
            if (password==null || password.length()<12 || password.startsWith("replace_"))
                throw new IllegalStateException("Set a generated AUTH_BOOTSTRAP_ADMIN_PASSWORD before local startup");
            transaction.executeWithoutResult(status -> service.insertUser(email,"Local administrator",password,Accounts.Role.ADMIN));
        };
    }
}
