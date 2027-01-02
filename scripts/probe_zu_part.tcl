set parts [get_parts -quiet xczu5eg-sfvc784-1-e]
if {[llength $parts] != 1} {
    puts stderr "Required PYNQ-ZU part xczu5eg-sfvc784-1-e was not found"
    exit 1
}
set boards [get_board_parts -quiet tul.com.tw:pynqzu:part0:1.1]
if {[llength $boards] != 1} {
    puts stderr "Required PYNQ-ZU board preset was not found"
    exit 1
}
puts "LOGRATION_PART=[lindex $parts 0]"
puts "LOGRATION_BOARD=[lindex $boards 0]"
exit 0
