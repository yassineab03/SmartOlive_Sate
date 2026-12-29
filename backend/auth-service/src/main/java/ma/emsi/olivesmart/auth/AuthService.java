package ma.emsi.olivesmart.auth;

import org.springframework.dao.DuplicateKeyException;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.*;
import java.util.*;
import static ma.emsi.olivesmart.auth.Accounts.*;

@Service
class AuthService {
    record Identity(UUID id,String email,String displayName,List<String> roles) {}
    record UserSummary(UUID id,String email,String displayName,Role role,boolean enabled) {}
    record UserPage(List<UserSummary> items,int page,int size,long totalElements,long totalPages) {}
    record Session(String accessToken,String tokenType,long expiresIn,String refreshToken,Instant refreshExpiresAt) {}
    private final AccountRepository repository;
    private final PasswordEncoder passwords;
    private final TokenService tokens;
    private final AuthProperties properties;
    private final Clock clock;
    private final String dummyHash;
    AuthService(AccountRepository repository,PasswordEncoder passwords,TokenService tokens,AuthProperties properties,Clock clock) {
        this.repository=repository; this.passwords=passwords; this.tokens=tokens; this.properties=properties; this.clock=clock;
        dummyHash=passwords.encode(UUID.randomUUID().toString());
    }
    static String normalize(String email) { return email.strip().toLowerCase(Locale.ROOT); }
    @Transactional
    public Session login(String email,String password) {
        User user=repository.lockByEmail(normalize(email)).orElse(null);
        boolean matches=passwords.matches(password,user==null ? dummyHash : user.passwordHash());
        if (user==null || !matches || !user.enabled()) throw ApiFailure.unauthorized();
        Instant now=clock.instant(); UUID family=UUID.randomUUID(); Instant expiry=now.plus(properties.refreshTtl());
        repository.insertFamily(family,user.id(),now,expiry);
        return issue(user,family,expiry);
    }
    // Reuse detection must commit the family revocation even though the response is 401.
    @Transactional(noRollbackFor=ApiFailure.class)
    public Session refresh(String value) {
        String hash=TokenService.hash(value);
        Refresh token=repository.byHash(hash).orElseThrow(ApiFailure::unauthorized);
        Family family=repository.lockFamily(token.familyId());
        token=repository.byHash(hash).orElseThrow(ApiFailure::unauthorized);
        Instant now=clock.instant();
        if (token.consumedAt()!=null) {
            repository.revoke(family.id(),now); throw ApiFailure.unauthorized();
        }
        User user=repository.byId(family.userId()).orElseThrow(ApiFailure::unauthorized);
        if (family.revokedAt()!=null || !family.expiresAt().isAfter(now) || !token.expiresAt().isAfter(now) || !user.enabled())
            throw ApiFailure.unauthorized();
        repository.consume(token.id(),now);
        return issue(user,family.id(),family.expiresAt());
    }
    private Session issue(User user,UUID family,Instant expiry) {
        String refresh=tokens.newRefresh();
        repository.insertRefresh(family,TokenService.hash(refresh),clock.instant(),expiry);
        return new Session(tokens.access(user,family),"Bearer",properties.accessTtl().toSeconds(),refresh,expiry);
    }
    @Transactional
    public void logout(String value) {
        repository.byHash(TokenService.hash(value)).ifPresent(token -> {
            repository.lockFamily(token.familyId()); repository.revoke(token.familyId(),clock.instant());
        });
    }
    Identity me(UUID userId) {
        User user=repository.byId(userId).filter(User::enabled).orElseThrow(ApiFailure::unauthorized);
        return identity(user);
    }
    private User admin(UUID actor) {
        User user=repository.lockById(actor).filter(User::enabled).orElseThrow(ApiFailure::unauthorized);
        if (user.role()!=Role.ADMIN) throw new ApiFailure(403,"forbidden","Administrator access required");
        return user;
    }
    @Transactional
    public Identity updateProfile(UUID actor,String displayName) {
        admin(actor);
        String name=displayName.strip();
        if (name.isEmpty() || name.length()>100) throw new ApiFailure(400,"invalid_request","Invalid display name");
        repository.updateName(actor,name);
        return identity(repository.byId(actor).orElseThrow(ApiFailure::unauthorized));
    }
    @Transactional
    public void changePassword(UUID actor,String currentPassword,String newPassword) {
        User user=admin(actor);
        if (!passwords.matches(currentPassword,user.passwordHash()))
            throw new ApiFailure(403,"current_password_invalid","Current password is incorrect");
        if (newPassword.length()<12 || newPassword.length()>128 || newPassword.isBlank())
            throw new ApiFailure(400,"invalid_request","Password must contain 12 to 128 characters");
        if (passwords.matches(newPassword,user.passwordHash()))
            throw new ApiFailure(400,"password_unchanged","Choose a different password");
        repository.updatePassword(actor,passwords.encode(newPassword),clock.instant());
    }
    @Transactional
    public Identity createUser(UUID actor,String email,String displayName,String password,Role role) {
        repository.byId(actor).filter(User::enabled).filter(user -> user.role()==Role.ADMIN)
                .orElseThrow(() -> new ApiFailure(403,"forbidden","Administrator access required"));
        return insertUser(email,displayName,password,role);
    }
    @Transactional
    public UserPage users(UUID actor,int page,int size,String query,Role role) {
        admin(actor);
        return repository.page(page,size,query,role);
    }
    @Transactional
    public UserSummary user(UUID actor,UUID id) {
        admin(actor);
        return repository.summary(id).orElseThrow(() -> new ApiFailure(404,"user_not_found","User not found"));
    }
    Identity insertUser(String email,String displayName,String password,Role role) {
        User user=new User(UUID.randomUUID(),normalize(email),displayName.strip(),passwords.encode(password),role,true);
        try { repository.insertUser(user,clock.instant()); }
        catch (DuplicateKeyException duplicate) { throw new ApiFailure(409,"account_exists","An account already exists"); }
        return identity(user);
    }
    static Identity identity(User user) { return new Identity(user.id(),user.email(),user.displayName(),List.of(user.role().name())); }
    @Scheduled(fixedDelayString="PT1H")
    public void purgeExpiredSessions() { repository.purgeExpired(clock.instant().minus(Duration.ofDays(1))); }
}
