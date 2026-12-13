package ma.emsi.olivesmart.orchard;
import org.junit.jupiter.api.Test;
import java.util.*;
import static org.assertj.core.api.Assertions.*;
class GeometryValidationTest {
    @Test void acceptsPolygonAndMultiPolygon() {
        var ring=List.of(List.of(-5.,34.),List.of(-4.,34.),List.of(-4.,35.),List.of(-5.,34.));
        GeometryValidation.validate(Map.of("type","Polygon","coordinates",List.of(ring)));
        GeometryValidation.validate(Map.of("type","MultiPolygon","coordinates",List.of(List.of(ring))));
    }
    @Test void rejectsMissingTypeUnexpectedCrsAndEmptyGeometry() {
        assertThatThrownBy(()->GeometryValidation.validate(Map.of())).isInstanceOf(ApiFailure.class);
        assertThatThrownBy(()->GeometryValidation.validate(Map.of("type","Point","coordinates",List.of(0,0)))).isInstanceOf(ApiFailure.class);
        assertThatThrownBy(()->GeometryValidation.validate(Map.of("type","Polygon","coordinates",List.of(),"crs","other"))).isInstanceOf(ApiFailure.class);
    }
    @Test void rejectsOpenAndShortRingsBeforeCallingPostgis() {
        assertThatThrownBy(()->GeometryValidation.validate(Map.of("type","Polygon","coordinates",List.of(List.of(List.of(0,0),List.of(1,0),List.of(1,1),List.of(0,1)))))).isInstanceOf(ApiFailure.class);
        assertThatThrownBy(()->GeometryValidation.validate(Map.of("type","Polygon","coordinates",List.of(List.of(List.of(0,0),List.of(1,0),List.of(0,0)))))).isInstanceOf(ApiFailure.class);
    }
    @Test void rejectsCoordinatesOutsideWgs84NonFiniteAndWrongDimensions() {
        for(var point:List.of(List.of(181.,30.),List.of(-5.,91.),List.of(Double.NaN,34.),List.of(-5.,34.,3.))) {
            assertThatThrownBy(()->GeometryValidation.validate(Map.of("type","Polygon","coordinates",List.of(List.of(point,point,point,point))))).isInstanceOf(ApiFailure.class);
        }
        assertThatThrownBy(()->GeometryValidation.validate(Map.of("type","Polygon","coordinates",List.of(List.of(0.,0.),List.of(1.,1.),List.of(0.,0.),List.of(0.,0.))))).isInstanceOf(ApiFailure.class);
    }
}
