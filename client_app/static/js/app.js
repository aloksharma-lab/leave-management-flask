(function ($) {
  "use strict";

  const csrfToken = $('meta[name="csrf-token"]').attr("content") || "";
  let cachedEmployeeLeaves = [];

  $.ajaxSetup({
    beforeSend: function (xhr, settings) {
      if (!/^(GET|HEAD|OPTIONS|TRACE)$/i.test(settings.type)) {
        xhr.setRequestHeader("X-CSRF-Token", csrfToken);
      }
      xhr.setRequestHeader("X-Requested-With", "XMLHttpRequest");
    }
  });

  function showAlert(message, type) {
    const alertBox = $("#global-alert");
    alertBox
      .removeClass("d-none alert-success alert-danger alert-warning alert-info")
      .addClass("alert-" + (type || "info"))
      .text(message);
  }

  function clearAlert() {
    $("#global-alert").addClass("d-none").text("");
  }

  function setBusy(isBusy, buttonSelector) {
    if (isBusy) {
      $("#loading-banner").removeClass("d-none").addClass("d-flex");
      if (buttonSelector) {
        $(buttonSelector).prop("disabled", true);
      }
    } else {
      $("#loading-banner").removeClass("d-flex").addClass("d-none");
      if (buttonSelector) {
        $(buttonSelector).prop("disabled", false);
      }
    }
  }

  function handleAjaxError(xhr, fallbackMsg) {
    const data = xhr.responseJSON || {};
    if (xhr.status === 401 && data.redirect) {
      window.location.href = data.redirect;
      return;
    }
    showAlert(data.error || fallbackMsg || "Request failed.", "danger");
  }

  function statusBadge(status) {
    const cls =
      status === "Approved"
        ? "bg-success-subtle text-success border border-success-subtle"
        : status === "Rejected"
        ? "bg-danger-subtle text-danger border border-danger-subtle"
        : "bg-warning-subtle text-warning-emphasis border border-warning-subtle";
    return $("<span>").addClass("badge status-badge " + cls).text(status);
  }

  function updateEmployeeSummary(leaves) {
    const total = leaves.length;
    const pending = leaves.filter((l) => l.status === "Pending").length;
    const approved = leaves.filter((l) => l.status === "Approved").length;
    const rejected = leaves.filter((l) => l.status === "Rejected").length;

    $("#stat-total").text(total);
    $("#stat-pending").text(pending);
    $("#stat-approved").text(approved);
    $("#stat-rejected").text(rejected);
  }

  function renderEmployeeTable(leaves) {
    cachedEmployeeLeaves = leaves;
    updateEmployeeSummary(leaves);

    const tbody = $("#employee-leaves-tbody");
    tbody.empty();

    if (!leaves.length) {
      const emptyRow = $("<tr>").append(
        $('<td colspan="6" class="text-center text-muted py-4">').text("No leave requests found.")
      );
      tbody.append(emptyRow);
      return;
    }

    leaves.forEach(function (item) {
      const tr = $("<tr>").attr("data-leave-id", item.id);
      tr.append($("<td>").addClass("fw-semibold").text(item.leave_type));
      tr.append($("<td>").text(item.start_date + " to " + item.end_date));
      tr.append($("<td>").addClass("reason-cell").text(item.reason));
      tr.append($("<td>").append(statusBadge(item.status)));
      tr.append($("<td>").text(item.admin_comment || "-"));

      const actionTd = $("<td>");
      if (item.status === "Pending") {
        const editBtn = $("<button>")
          .attr("type", "button")
          .addClass("btn btn-sm btn-outline-secondary me-1 edit-leave-btn")
          .attr("data-id", item.id)
          .text("Edit");
        const cancelBtn = $("<button>")
          .attr("type", "button")
          .addClass("btn btn-sm btn-outline-danger cancel-leave-btn")
          .attr("data-id", item.id)
          .text("Cancel");
        actionTd.append(editBtn, cancelBtn);
      } else {
        actionTd.append($('<span class="text-muted small">').text("Locked"));
      }
      tr.append(actionTd);
      tbody.append(tr);
    });
  }

  function loadEmployeeLeaves() {
    setBusy(true, "#refresh-employee-leaves");
    $.ajax({
      url: "/ajax/leaves",
      method: "GET"
    })
      .done(function (data) {
        renderEmployeeTable(data.leaves || []);
      })
      .fail(function (xhr) {
        handleAjaxError(xhr, "Unable to load leave requests.");
      })
      .always(function () {
        setBusy(false, "#refresh-employee-leaves");
      });
  }

  function resetEmployeeForm() {
    $("#editing-leave-id").val("");
    $("#leave-form-title").text("Submit Leave Request");
    $("#leave-submit-btn").text("Submit Request");
    $("#cancel-edit-btn").addClass("d-none");
    $("#leave-form")[0].reset();
  }

  function renderAdminTable(leaves) {
    const tbody = $("#admin-leaves-tbody");
    tbody.empty();

    if (!leaves.length) {
      tbody.append(
        $("<tr>").append(
          $('<td colspan="7" class="text-center text-muted py-4">').text("No leave requests match filters.")
        )
      );
      return;
    }

    leaves.forEach(function (item) {
      const tr = $("<tr>").attr("data-leave-id", item.id);
      tr.append($("<td>").addClass("text-muted").text("#" + item.id));
      tr.append($("<td>").addClass("fw-medium").text((item.employee_name || "") + " (ID: " + item.employee_id + ")"));
      tr.append($("<td>").text(item.leave_type));
      tr.append($("<td>").text(item.start_date + " to " + item.end_date));
      tr.append($("<td>").addClass("reason-cell").text(item.reason));
      tr.append($("<td>").append(statusBadge(item.status)));

      const actionTd = $("<td>");
      if (item.status === "Pending") {
        const commentInput = $("<input>")
          .attr("type", "text")
          .addClass("form-control form-control-sm mb-2 decision-comment")
          .attr("placeholder", "Optional comment");
        const approveBtn = $("<button>")
          .attr("type", "button")
          .addClass("btn btn-sm btn-success me-1 decide-btn")
          .attr("data-id", item.id)
          .attr("data-decision", "Approved")
          .text("Approve");
        const rejectBtn = $("<button>")
          .attr("type", "button")
          .addClass("btn btn-sm btn-danger decide-btn")
          .attr("data-id", item.id)
          .attr("data-decision", "Rejected")
          .text("Reject");
        actionTd.append(commentInput, approveBtn, rejectBtn);
      } else {
        actionTd.append($('<span class="text-muted small">').text(item.admin_comment || "Finalized"));
      }
      tr.append(actionTd);
      tbody.append(tr);
    });
  }

  function loadAdminLeaves() {
    const params = {};
    const st = $("#filter-status").val();
    const empId = $("#filter-employee-id").val();
    const startDt = $("#filter-start-date").val();
    if (st) params.status = st;
    if (empId) params.employee_id = empId;
    if (startDt) params.start_date = startDt;

    setBusy(true, "#apply-filters-btn");
    $.ajax({
      url: "/ajax/leaves",
      method: "GET",
      data: params
    })
      .done(function (data) {
        renderAdminTable(data.leaves || []);
      })
      .fail(function (xhr) {
        handleAjaxError(xhr, "Unable to load organization leave requests.");
      })
      .always(function () {
        setBusy(false, "#apply-filters-btn");
      });
  }

  $(function () {
    $("#login-form").on("submit", function (e) {
      e.preventDefault();
      clearAlert();
      const email = $("#login-email").val().trim();
      const password = $("#login-password").val();
      if (!email || !password) {
        showAlert("Please enter both email and password.", "warning");
        return;
      }

      setBusy(true, "#login-submit-btn");
      $.ajax({
        url: "/ajax/login",
        method: "POST",
        contentType: "application/json",
        data: JSON.stringify({ email: email, password: password })
      })
        .done(function (data) {
          window.location.href = data.redirect || "/";
        })
        .fail(function (xhr) {
          handleAjaxError(xhr, "Login failed.");
        })
        .always(function () {
          setBusy(false, "#login-submit-btn");
        });
    });

    $("#logout-btn").on("click", function () {
      setBusy(true, "#logout-btn");
      $.ajax({
        url: "/ajax/logout",
        method: "POST"
      })
        .done(function (data) {
          window.location.href = data.redirect || "/login";
        })
        .fail(function () {
          window.location.href = "/login";
        });
    });

    if ($("#employee-leaves-tbody").length) {
      loadEmployeeLeaves();

      $("#refresh-employee-leaves").on("click", function () {
        clearAlert();
        loadEmployeeLeaves();
      });

      $("#cancel-edit-btn").on("click", function () {
        resetEmployeeForm();
      });

      $(document).on("click", ".edit-leave-btn", function () {
        clearAlert();
        const id = Number($(this).attr("data-id"));
        const target = cachedEmployeeLeaves.find((item) => item.id === id);
        if (!target) return;

        $("#editing-leave-id").val(target.id);
        $("#leave-type").val(target.leave_type);
        $("#start-date").val(target.start_date);
        $("#end-date").val(target.end_date);
        $("#leave-reason").val(target.reason);
        $("#leave-form-title").text("Edit Pending Leave #" + target.id);
        $("#leave-submit-btn").text("Save Changes");
        $("#cancel-edit-btn").removeClass("d-none");
      });

      $(document).on("click", ".cancel-leave-btn", function () {
        clearAlert();
        const id = Number($(this).attr("data-id"));
        const btn = $(this);
        setBusy(true, btn);
        $.ajax({
          url: "/ajax/leaves/" + id,
          method: "DELETE"
        })
          .done(function (data) {
            showAlert(data.message || "Leave request cancelled.", "success");
            if (Number($("#editing-leave-id").val()) === id) {
              resetEmployeeForm();
            }
            loadEmployeeLeaves();
          })
          .fail(function (xhr) {
            handleAjaxError(xhr, "Failed to cancel leave request.");
          })
          .always(function () {
            setBusy(false, btn);
          });
      });

      $("#leave-form").on("submit", function (e) {
        e.preventDefault();
        clearAlert();

        const editingId = $("#editing-leave-id").val();
        const payload = {
          leave_type: $("#leave-type").val(),
          start_date: $("#start-date").val(),
          end_date: $("#end-date").val(),
          reason: $("#leave-reason").val().trim()
        };

        const isEdit = Boolean(editingId);
        const url = isEdit ? "/ajax/leaves/" + editingId : "/ajax/leaves";
        const method = isEdit ? "PATCH" : "POST";

        setBusy(true, "#leave-submit-btn");
        $.ajax({
          url: url,
          method: method,
          contentType: "application/json",
          data: JSON.stringify(payload)
        })
          .done(function (data) {
            showAlert(data.message || "Leave request saved.", "success");
            resetEmployeeForm();
            loadEmployeeLeaves();
          })
          .fail(function (xhr) {
            handleAjaxError(xhr, "Validation or submission error.");
          })
          .always(function () {
            setBusy(false, "#leave-submit-btn");
          });
      });
    }

    if ($("#admin-leaves-tbody").length) {
      loadAdminLeaves();

      $("#admin-filter-form").on("submit", function (e) {
        e.preventDefault();
        clearAlert();
        loadAdminLeaves();
      });

      $("#reset-filters-btn").on("click", function () {
        $("#admin-filter-form")[0].reset();
        clearAlert();
        loadAdminLeaves();
      });

      $("#create-user-form").on("submit", function (e) {
        e.preventDefault();
        clearAlert();

        const payload = {
          full_name: $("#new-user-name").val().trim(),
          email: $("#new-user-email").val().trim(),
          password: $("#new-user-password").val(),
          role: $("#new-user-role").val()
        };

        setBusy(true, "#create-user-btn");
        $.ajax({
          url: "/ajax/users",
          method: "POST",
          contentType: "application/json",
          data: JSON.stringify(payload)
        })
          .done(function (data) {
            const created = data.user || {};
            const label = created.id ? created.email + " (ID: " + created.id + ")" : created.email;
            showAlert("Created account for " + label + ".", "success");
            $("#create-user-form")[0].reset();
          })
          .fail(function (xhr) {
            handleAjaxError(xhr, "Unable to create user account.");
          })
          .always(function () {
            setBusy(false, "#create-user-btn");
          });
      });

      $(document).on("click", ".decide-btn", function () {
        clearAlert();
        const id = Number($(this).attr("data-id"));
        const decision = $(this).attr("data-decision");
        const row = $(this).closest("tr");
        const comment = row.find(".decision-comment").val().trim();
        const rowButtons = row.find(".decide-btn");

        setBusy(true, rowButtons);
        $.ajax({
          url: "/ajax/leaves/" + id + "/decision",
          method: "PATCH",
          contentType: "application/json",
          data: JSON.stringify({
            status: decision,
            admin_comment: comment || null
          })
        })
          .done(function (data) {
            showAlert(data.message || "Decision recorded.", "success");
            loadAdminLeaves();
          })
          .fail(function (xhr) {
            handleAjaxError(xhr, "Unable to record decision.");
          })
          .always(function () {
            setBusy(false, rowButtons);
          });
      });
    }
  });
})(jQuery);
