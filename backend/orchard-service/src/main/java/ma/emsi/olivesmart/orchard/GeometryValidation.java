package ma.emsi.olivesmart.orchard;
import java.util.*;

final class GeometryValidation {
    private GeometryValidation() {}
    static void validate(Map<String,Object> geometry) {
        if (!(geometry.get("type") instanceof String type) || !Set.of("Polygon","MultiPolygon").contains(type)
                || !geometry.keySet().equals(Set.of("type","coordinates"))) throw ApiFailure.invalid("Only Polygon/MultiPolygon WGS84 geometries are accepted");
        int[] count={0};
        var coordinates=array(geometry.get("coordinates"));
        if(type.equals("Polygon"))polygon(coordinates,count);
        else for(Object polygon:coordinates)polygon(array(polygon),count);
    }
    private static List<?> array(Object value) {
        if(!(value instanceof List<?> list)||list.isEmpty())throw ApiFailure.invalid("Empty or invalid geometry");return list;
    }
    private static void polygon(List<?> rings,int[] count) {
        for(Object object:rings) {
            var ring=array(object);
            if(ring.size()<4)throw ApiFailure.invalid("Polygon rings need at least four positions");
            for(Object p:ring) {
                var point=array(p);
                if(point.size()!=2||!(point.get(0) instanceof Number)||!(point.get(1) instanceof Number))throw ApiFailure.invalid("Expected longitude/latitude pairs");
                double x=((Number)point.get(0)).doubleValue(),y=((Number)point.get(1)).doubleValue();
                if(!Double.isFinite(x)||!Double.isFinite(y)||Math.abs(x)>180||Math.abs(y)>90||++count[0]>10000)
                    throw ApiFailure.invalid("Invalid coordinates or geometry too large");
            }
            var first=array(ring.getFirst());var last=array(ring.getLast());
            if(((Number)first.get(0)).doubleValue()!=((Number)last.get(0)).doubleValue()
                    ||((Number)first.get(1)).doubleValue()!=((Number)last.get(1)).doubleValue())throw ApiFailure.invalid("Polygon rings must be closed");
        }
    }
}
