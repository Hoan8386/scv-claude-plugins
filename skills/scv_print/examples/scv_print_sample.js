/**
 * Nội dung:
 * Key:
 * =======================================================================================
 *  Date                Author                  Description
 */
define([
    "N/record", "N/url", 'N/runtime',
    "../lib/scv_lib_pdf.js",
    '../common/scv_common_ext_performent.js',

    '../cons/scv_cons_format.js',
    '../cons/scv_cons_role.js',
    '../cons/scv_cons_subsidiary.js',
    '../cons/scv_cons_search_print_sample.js',
], (
        record, url, runtime,
        libPdf,
        commonExtPerformance,

        constFormat,
        constRole,
        constSubsidiary,
        constSearchSample,
    ) => {

        const validatePrint = (curRec) =>{
            let curUser = runtime.getCurrentUser();

            if(curUser.role !== constRole.Records.Administrator.ID && curUser.subsidiary != constSubsidiary.Records.SampleSub.ID) return false;

            let arrLine01 = constSearchSample.getDataSource({
                internalid: curRec.id
            });
            if(arrLine01.length == 0) return false;

            return true;
        }

        const addBtnPrint = (scriptContext, curRec) => {
            if(!validatePrint(curRec)) return null;

            let form = scriptContext.form;

            let urlScript = url.resolveScript({
                scriptId: 'customscript_scv_sl_print',
                deploymentId: 'customdeploy_scv_sl_print',
                params: {
                    recordId: curRec.id,
                    recordType: curRec.type,
                    printFile: "scv_print_sample",
                }
            });

            form.addButton({
                id: "custpage_scv_btn_print_sample_pdf",
                label: "Sample",
                functionName: "window.open('" + urlScript + "');"
            });
        };

        const generateFilePDF = (_params) => {
            commonExtPerformance.startTime("scv_print_sample");

            let curRec = record.load({ type: _params.recordType, id: _params.recordId });

            if (!validatePrint(curRec)){
                throw new Error("Không đủ điều kiện để in ấn");
            }

            let renderer = renderPDF(curRec);

            renderer.addRecord('record', curRec);

            let filePDF = renderer.renderAsPdf();

            commonExtPerformance.endTime("scv_print_sample");

            return filePDF;
        };

        const renderPDF = (curRec) =>{
            const renderer = libPdf.renderTemplateWithXml("scv_print_sample");

            let subsidiaryId = curRec.getValue("subsidiary");
            let subsidiaryRec = record.load({type: "subsidiary", id: subsidiaryId});
            renderer.addRecord('subsidiary', subsidiaryRec);

            let arrLine01 = constSearchSample.getDataSource({ internalid: curRec.id });
            let objLineFirst = arrLine01[0] ?? {};

            let subTotal = 0;
            let taxableAmt = 0;
            let taxTotal = 0;

            let arrLine = arrLine01.filter(objLine => !!objLine.item).map((objLine, idx) => {
                let amount = objLine.amount * 1 || 0;
                let tax = objLine.tax * 1 || 0;

                subTotal += amount;
                if(tax > 0){
                    taxableAmt += amount;
                    taxTotal += tax;
                }

                return {
                    stt: String(idx + 1),
                    item: objLine.item_display || objLine.item,
                    amount: formatMoney(amount),
                    tax: tax > 0 ? formatMoney(tax) : '',
                    amountWithTax: formatMoney(amount + tax),
                };
            });
            arrLine.forEach(objLine => libPdf.formatDataXMLWithObject(objLine));

            let objResult = {
                attention: objLineFirst.attention || '',
                date: formatDateLong(objLineFirst.date),
                creditNo: objLineFirst.credit_no || '',
                terms: objLineFirst.terms_display || objLineFirst.terms || '',
                employeeId: objLineFirst.employee_id || '',
                wpNo: objLineFirst.wp_no || '',
                finNo: objLineFirst.fin_no || '',

                subTotal: formatMoney(subTotal),
                taxableAmount: formatMoney(taxableAmt),
                taxTotal: formatMoney(taxTotal),
                total: formatMoney(subTotal + taxTotal),

                subName: subsidiaryRec.getValue("legalname") || '',
            };
            libPdf.formatDataXMLWithObject(objResult);

            objResult.address = libPdf.formatDataXML(objLineFirst.address || '').replace(/\r?\n/g, "<br/>");
            objResult.memo = libPdf.formatDataXML(objLineFirst.memo || '').replace(/\r?\n/g, "<br/>");
            objResult.lines = arrLine;

            renderer.addCustomDataSource({
                format: "OBJECT",
                alias: 'result',
                data: objResult
            });

            return renderer;
        }

        const formatMoney = (_number) =>{
            return "S$" + constFormat.formatNumber(_number.toFixed(2), 2, {
                groupSeparator: ',',
                decimalSeparator: '.',
            });
        }

        const formatDateLong = (_value) =>{
            let date = constFormat.parseDate(_value);
            if (!date) return _value || '';
            return `${String(date.getDate()).padStart(2, '0')} ${constFormat.RECORDS.MONTHS[date.getMonth()]} ${date.getFullYear()}`;
        }

        return { addBtnPrint, generateFilePDF };
    });
