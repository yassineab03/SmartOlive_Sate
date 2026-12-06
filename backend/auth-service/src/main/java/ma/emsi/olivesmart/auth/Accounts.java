package ma.emsi.olivesmart.auth;

import java.time.Instant;
import java.util.UUID;

final class Accounts {
    private Accounts() {}
    enum Role { ADMIN, AGRONOMIST, FARMER }
    record User(UUID id, String email, String displayName, String passwordHash, Role role, boolean enabled) {}
    record Family(UUID id, UUID userId, Instant expiresAt, Instant revokedAt) {}
    record Refresh(UUID id, UUID familyId, Instant expiresAt, Instant consumedAt) {}
}
