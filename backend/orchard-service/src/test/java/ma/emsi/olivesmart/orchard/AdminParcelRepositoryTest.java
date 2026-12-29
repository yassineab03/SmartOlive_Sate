package ma.emsi.olivesmart.orchard;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import java.util.*;
import static org.assertj.core.api.Assertions.assertThat;

class AdminParcelRepositoryTest {
    JdbcTemplate jdbc;
    OrchardRepository repository;
    UUID first=UUID.randomUUID(),second=UUID.randomUUID(),hidden=UUID.randomUUID(),user=UUID.randomUUID();
    @BeforeEach void fixture() {
        jdbc=new JdbcTemplate(new DriverManagerDataSource("jdbc:h2:mem:"+UUID.randomUUID()+";MODE=PostgreSQL;DB_CLOSE_DELAY=-1","sa",""));
        jdbc.execute("CREATE TABLE orchard_sources(id UUID PRIMARY KEY,status VARCHAR(20))");
        jdbc.execute("CREATE TABLE orchard_parcels(id UUID PRIMARY KEY,name VARCHAR(160),region VARCHAR(100),source_id VARCHAR(160),source UUID)");
        jdbc.execute("CREATE TABLE orchard_parcel_access(parcel_id UUID,user_id UUID)");
        UUID complete=UUID.randomUUID(),partial=UUID.randomUUID();
        jdbc.update("INSERT INTO orchard_sources VALUES (?,?),(?,?)",complete,"COMPLETE",partial,"IN_PROGRESS");
        jdbc.update("INSERT INTO orchard_parcels VALUES (?,?,?,?,?),(?,?,?,?,?),(?,?,?,?,?)",first,"Oliveraie 100%_!","Doukkala","TEST_001",complete,
                second,"Verger B","Gharb","TEST_002",complete,hidden,"Import caché","Doukkala","TEST_003",partial);
        jdbc.update("INSERT INTO orchard_parcel_access VALUES (?,?),(?,?)",first,user,hidden,user);
        repository=new OrchardRepository(jdbc,null);
    }
    @SuppressWarnings("unchecked") List<Map<String,Object>> items(Map<String,Object> page){return (List<Map<String,Object>>)page.get("items");}
    @Test void finalizedSummariesHaveStablePaginationWithoutGeometry() {
        var page=repository.adminPage(0,1,"",null);
        assertThat(page.get("totalElements")).isEqualTo(2L);assertThat(page.get("totalPages")).isEqualTo(2L);
        assertThat(items(page)).hasSize(1);assertThat(items(page).getFirst()).containsEntry("id",first).containsOnlyKeys("id","name","region","sourceId");
        assertThat(items(repository.adminPage(1,1,"",null)).getFirst()).containsEntry("id",second);
        assertThat(items(repository.adminPage(10,1,"",null))).isEmpty();
    }
    @Test void searchesNamesRegionsAndSourceIdsWithLiteralWildcards() {
        for(String query:List.of("  DOUKKALA  ","100%_!","TEST_001"))
            assertThat(items(repository.adminPage(0,10,query,null))).extracting(p->p.get("id")).containsExactly(first);
        assertThat(items(repository.adminPage(0,10,"gharb",null))).extracting(p->p.get("id")).containsExactly(second);
        assertThat(items(repository.adminPage(0,10,"' OR 1=1 --",null))).isEmpty();
    }
    @Test void assignmentsExcludeIncompleteSourcesAndRevocationIsImmediate() {
        assertThat(items(repository.adminPage(0,10,"",user))).extracting(p->p.get("id")).containsExactly(first);
        assertThat(items(repository.adminPage(0,10,"Gharb",user))).isEmpty();
        assertThat(items(repository.adminPage(0,10,"",UUID.randomUUID()))).isEmpty();
        jdbc.update("DELETE FROM orchard_parcel_access WHERE parcel_id=? AND user_id=?",first,user);
        assertThat(repository.adminPage(0,10,"",user).get("totalElements")).isEqualTo(0L);
    }
}
