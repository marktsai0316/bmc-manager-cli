def integer($min): type == "number" and . >= $min and . <= 2147483647 and floor == .;
select(length == 1) | .[0] |
select(type == "object" and (keys - ["output","timeout","retry"] == [])) |
({output:"table",timeout:30,retry:2} + .) |
select((.output == "table" or .output == "json") and
       (.timeout | integer(1)) and (.retry | integer(0))) |
[.output,.timeout,.retry] | @tsv
