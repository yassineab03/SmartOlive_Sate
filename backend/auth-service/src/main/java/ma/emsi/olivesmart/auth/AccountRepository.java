package ma.emsi.olivesmart.auth;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Repository;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;
import java.util.ArrayList;
import java.util.Locale;
import static ma.emsi.olivesmart.auth.Accounts.*;

@Repository
class AccountRepository {
    private final JdbcTemplate jdbc;
    AccountRepository(JdbcTemplate jdbc) { this.jdbc = jdbc; }
    private final RowMapper<User> users = (rs, row) -> new User(rs.getObject("id", UUID.class),
            rs.getString("email"), rs.getString("display_name"), rs.getString("password_hash"),
            Role.valueOf(rs.getString("role")), rs.getBoolean("enabled"));
    Optional<User> byEmail(String email) {
        return jdbc.query("SELECT * FROM auth_users WHERE email = ?", users, email).stream().findFirst();
    }
    Optional<User> byId(UUID id) {
        return jdbc.query("SELECT * FROM auth_users WHERE id = ?", users, id).stream().findFirst();
    }
    private final RowMapper<AuthService.UserSummary> summaries=(rs,row) -> new AuthService.UserSummary(
            rs.getObject("id",UUID.class),rs.getString("email"),rs.getString("display_name"),
            Role.valueOf(rs.getString("role")),rs.getBoolean("enabled"));
    Optional<AuthService.UserSummary> summary(UUID id) {
        return jdbc.query("SELECT id,email,display_name,role,enabled FROM auth_users WHERE id=?",summaries,id).stream().findFirst();
    }
    AuthService.UserPage page(int page,int size,String query,Role role) {
        String needle=query.strip().toLowerCase(Locale.ROOT).replace("!","!!").replace("%","!%").replace("_","!_");
        String filter=" WHERE (LOWER(email) LIKE ? ESCAPE '!' OR LOWER(display_name) LIKE ? ESCAPE '!')";
        var args=new ArrayList<Object>();args.add("%"+needle+"%");args.add("%"+needle+"%");
        if(role!=null){filter+=" AND role=?";args.add(role.name());}
        Long total=jdbc.queryForObject("SELECT COUNT(*) FROM auth_users"+filter,Long.class,args.toArray());
        args.add(size);args.add((long)page*size);
        var items=jdbc.query("SELECT id,email,display_name,role,enabled FROM auth_users"+filter+" ORDER BY email,id LIMIT ? OFFSET ?",summaries,args.toArray());
        return new AuthService.UserPage(items,page,size,total,(total+size-1)/size);
    }
    Optional<User> lockByEmail(String email) {
        return jdbc.query("SELECT * FROM auth_users WHERE email = ? FOR UPDATE",users,email).stream().findFirst();
    }
    Optional<User> lockById(UUID id) {
        return jdbc.query("SELECT * FROM auth_users WHERE id = ? FOR UPDATE",users,id).stream().findFirst();
    }
    void updateName(UUID id,String name) {
        jdbc.update("UPDATE auth_users SET display_name = ? WHERE id = ?",name,id);
    }
    void updatePassword(UUID id,String hash,Instant now) {
        jdbc.update("UPDATE auth_users SET password_hash = ? WHERE id = ?",hash,id);
        jdbc.update("UPDATE auth_refresh_families SET revoked_at = COALESCE(revoked_at, ?) WHERE user_id = ?",Timestamp.from(now),id);
    }
    void insertUser(User user, Instant now) {
        jdbc.update("INSERT INTO auth_users(id,email,display_name,password_hash,role,enabled,created_at) VALUES (?,?,?,?,?,?,?)",
                user.id(), user.email(), user.displayName(), user.passwordHash(), user.role().name(), user.enabled(), Timestamp.from(now));
    }
    void insertFamily(UUID id, UUID user, Instant now, Instant expiry) {
        jdbc.update("INSERT INTO auth_refresh_families(id,user_id,created_at,expires_at) VALUES (?,?,?,?)", id, user, Timestamp.from(now), Timestamp.from(expiry));
    }
    Family lockFamily(UUID id) {
        return jdbc.queryForObject("SELECT * FROM auth_refresh_families WHERE id = ? FOR UPDATE", (rs, row) -> {
            Timestamp revoked = rs.getTimestamp("revoked_at");
            return new Family(rs.getObject("id",UUID.class), rs.getObject("user_id",UUID.class),
                    rs.getTimestamp("expires_at").toInstant(), revoked == null ? null : revoked.toInstant());
        }, id);
    }
    void insertRefresh(UUID family, String hash, Instant now, Instant expiry) {
        jdbc.update("INSERT INTO auth_refresh_tokens(id,family_id,token_hash,created_at,expires_at) VALUES (?,?,?,?,?)",
                UUID.randomUUID(), family, hash, Timestamp.from(now), Timestamp.from(expiry));
    }
    Optional<Refresh> byHash(String hash) {
        return jdbc.query("SELECT * FROM auth_refresh_tokens WHERE token_hash = ?", (rs, row) -> {
            Timestamp consumed = rs.getTimestamp("consumed_at");
            return new Refresh(rs.getObject("id",UUID.class), rs.getObject("family_id",UUID.class),
                    rs.getTimestamp("expires_at").toInstant(), consumed == null ? null : consumed.toInstant());
        }, hash).stream().findFirst();
    }
    void consume(UUID id, Instant now) {
        jdbc.update("UPDATE auth_refresh_tokens SET consumed_at = ? WHERE id = ?", Timestamp.from(now), id);
    }
    void revoke(UUID family, Instant now) {
        jdbc.update("UPDATE auth_refresh_families SET revoked_at = COALESCE(revoked_at, ?) WHERE id = ?", Timestamp.from(now), family);
    }
    void purgeExpired(Instant before) {
        jdbc.update("DELETE FROM auth_refresh_families WHERE expires_at < ?", Timestamp.from(before));
    }
}
