set parts [get_parts -quiet xc7z020clg400-1]
if {[llength $parts] != 1} {
    puts stderr "Required part xc7z020clg400-1 was not found"
    exit 1
}
puts "LOGRATION_PART=[lindex $parts 0]"
exit 0
