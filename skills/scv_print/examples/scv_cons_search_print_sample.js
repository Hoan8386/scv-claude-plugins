/**
 * Nội dung: SS1 - SCV Sample Print form (do not edit)
 * Key:
 * =======================================================================================
 *  Date                Author                  Description
 */
define(["N/search",

    "../cons/scv_cons_search.js"
], function (search,

    constSearch
) {
    const TYPE = "creditmemo";
    const ID = "customsearch_scv_sample_print";

    const Records = {};

    const getDataSource = (_params) => {
        let filters = [];

		if (_params.internalid) {
			filters.push(search.createFilter({
				name: 'internalid', operator: 'anyof', values: _params.internalid
			}));
		}
        else{
            return [];
        }

        return constSearch.getDataSource_Mixed(ID, filters, [], Records);
    };

    return {
        ID,
        TYPE,
        Records,
        getDataSource,
    };
});
