frappe.pages['tape-chart'].on_page_load = function (wrapper) {
  const page = frappe.ui.make_app_page({
    parent: wrapper,
    title: __('Tape Chart'),
    single_column: true,
  });

  const $container = $(frappe.render_template('tape_chart')).appendTo(page.main);

  const state = {
    startDate: frappe.datetime.get_today(),
    days: 14,
    roomType: '',
    roomStatus: '',
    rooms: [],
    roomTypes: [],
    reservations: [],
    isSamplePreview: false,
  };

  const STATUS_CLASS_MAP = {
    Available: 'tc-status-available',
    Occupied: 'tc-status-occupied',
    Dirty: 'tc-status-dirty',
    Cleaning: 'tc-status-cleaning',
    'Out of Order': 'tc-status-out-of-order',
  };

  function getSourceBadgeClass(source) {
    const normalized = (source || '').toLowerCase();
    if (normalized.includes('website') || normalized.includes('direct')) {
      return 'tc-source-direct';
    }
    if (
      normalized.includes('makemytrip') ||
      normalized.includes('goibibo') ||
      normalized.includes('booking') ||
      normalized.includes('agoda') ||
      normalized.includes('expedia') ||
      normalized.includes('airbnb') ||
      normalized.includes('yatra')
    ) {
      return 'tc-source-online';
    }
    if (normalized.includes('agent') || normalized.includes('corporate') || normalized.includes('company')) {
      return 'tc-source-agent';
    }
    return 'tc-source-offline';
  }

  function addDays(dateStr, offset) {
    return frappe.datetime.add_days(dateStr, offset);
  }

  function buildDateColumns(startDate, days) {
    const cols = [];
    const today = frappe.datetime.get_today();
    for (let i = 0; i < days; i += 1) {
      const iso = addDays(startDate, i);
      const dt = frappe.datetime.str_to_obj(iso);
      const weekday = dt.toLocaleDateString(undefined, { weekday: 'short' });
      const label = dt.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
      const isWeekend = dt.getDay() === 0 || dt.getDay() === 6;
      cols.push({ iso, weekday, label, isWeekend, isToday: iso === today });
    }
    return cols;
  }

  function getSamplePreviewData(startDate) {
    return {
      roomTypes: [
        { name: 'Standard' },
        { name: 'Deluxe' },
        { name: 'Suite' },
      ],
      rooms: [
        { name: '101', room_number: '101', room_type: 'Standard', floor: '1', status: 'Occupied' },
        { name: '102', room_number: '102', room_type: 'Standard', floor: '1', status: 'Available' },
        { name: '103', room_number: '103', room_type: 'Standard', floor: '1', status: 'Dirty' },
        { name: '201', room_number: '201', room_type: 'Deluxe', floor: '2', status: 'Occupied' },
        { name: '202', room_number: '202', room_type: 'Deluxe', floor: '2', status: 'Cleaning' },
        { name: '301', room_number: '301', room_type: 'Suite', floor: '3', status: 'Out of Order' },
      ],
      reservations: [
        {
          name: 'RES-SAMPLE-001',
          traveller_name: 'Asha Rao',
          room: '101',
          room_type: 'Standard',
          check_in_date: startDate,
          check_out_date: addDays(startDate, 3),
          status: 'Checked In',
          booking_source: 'Direct Website',
        },
        {
          name: 'RES-SAMPLE-002',
          traveller_name: 'Vikram Mehta',
          room: '201',
          room_type: 'Deluxe',
          check_in_date: addDays(startDate, 1),
          check_out_date: addDays(startDate, 4),
          status: 'Confirmed',
          booking_source: 'MakeMyTrip',
        },
        {
          name: 'RES-SAMPLE-003',
          traveller_name: 'Meera Nair',
          room: '102',
          room_type: 'Standard',
          check_in_date: addDays(startDate, 2),
          check_out_date: addDays(startDate, 5),
          status: 'Confirmed',
          booking_source: 'Travel Agent',
        },
      ],
    };
  }

  function populateRoomTypeFilter() {
    const $select = $container.find('#tc-room-type');
    const current = state.roomType;
    $select.empty().append('<option value="">All Room Types</option>');
    state.roomTypes.forEach((rt) => {
      const val = rt.name || rt.room_type_name;
      $select.append($('<option>').val(val).text(val));
    });
    $select.val(current);
  }

  function findReservationForCell(roomName, isoDate) {
    return state.reservations.find((res) => {
      if (res.room !== roomName) return false;
      if (res.status === 'Cancelled' || res.status === 'No Show') return false;
      return isoDate >= res.check_in_date && isoDate < res.check_out_date;
    });
  }

  function openNewReservationModal(prefill = {}) {
    const dialog = new frappe.ui.Dialog({
      title: __('New Reservation'),
      fields: [
        {
          fieldname: 'traveller_name',
          label: __('Traveller Name'),
          fieldtype: 'Data',
          reqd: 1,
          default: prefill.traveller_name || '',
        },
        {
          fieldname: 'guest',
          label: __('Guest (Customer)'),
          fieldtype: 'Link',
          options: 'Customer',
          reqd: 1,
        },
        {
          fieldname: 'room_type',
          label: __('Room Type'),
          fieldtype: 'Link',
          options: 'Room Type',
          reqd: 1,
          default: prefill.room_type || '',
        },
        {
          fieldname: 'room',
          label: __('Room'),
          fieldtype: 'Link',
          options: 'Room',
          default: prefill.room || '',
        },
        {
          fieldname: 'check_in_date',
          label: __('Check-in Date'),
          fieldtype: 'Date',
          reqd: 1,
          default: prefill.check_in_date || state.startDate,
        },
        {
          fieldname: 'check_out_date',
          label: __('Check-out Date'),
          fieldtype: 'Date',
          reqd: 1,
          default: prefill.check_out_date || addDays(prefill.check_in_date || state.startDate, 1),
        },
        {
          fieldname: 'booking_source',
          label: __('Booking Source'),
          fieldtype: 'Link',
          options: 'Booking Source',
          reqd: 1,
        },
      ],
      primary_action_label: __('Create Reservation'),
      primary_action(values) {
        frappe.call({
          method: 'frappe.client.insert',
          args: {
            doc: {
              doctype: 'Reservation',
              status: 'Confirmed',
              ...values,
            },
          },
          callback(r) {
            if (!r.exc) {
              frappe.show_alert({ message: __('Reservation created'), indicator: 'green' });
              dialog.hide();
              loadTapeChartData();
            }
          },
        });
      },
    });
    dialog.show();
  }

  function openReservationActionModal(res) {
    const canCheckIn = res.status === 'Confirmed' && !state.isSamplePreview;
    const dialog = new frappe.ui.Dialog({
      title: __('Reservation {0}', [res.name]),
      fields: [
        {
          fieldtype: 'HTML',
          fieldname: 'details',
          options: `
            <div style="line-height:1.6;">
              <div><strong>${__('Guest')}:</strong> ${frappe.utils.escape_html(res.traveller_name || '')}</div>
              <div><strong>${__('Room')}:</strong> ${frappe.utils.escape_html(res.room || '')}</div>
              <div><strong>${__('Stay')}:</strong> ${frappe.utils.escape_html(res.check_in_date)} &rarr; ${frappe.utils.escape_html(res.check_out_date)}</div>
              <div><strong>${__('Status')}:</strong> ${frappe.utils.escape_html(res.status)}</div>
              <div><strong>${__('Source')}:</strong> ${frappe.utils.escape_html(res.booking_source || '')}</div>
            </div>
          `,
        },
      ],
      primary_action_label: canCheckIn ? __('Quick Check-In') : __('Open Reservation'),
      primary_action() {
        if (canCheckIn) {
          frappe.call({
            method: 'frappe.client.set_value',
            args: {
              doctype: 'Reservation',
              name: res.name,
              fieldname: 'status',
              value: 'Checked In',
            },
            callback(r) {
              if (!r.exc) {
                frappe.show_alert({ message: __('Guest checked in'), indicator: 'green' });
                dialog.hide();
                loadTapeChartData();
              }
            },
          });
        } else if (!state.isSamplePreview) {
          dialog.hide();
          frappe.set_route('Form', 'Reservation', res.name);
        } else {
          dialog.hide();
        }
      },
    });
    dialog.show();
  }

  function renderGrid() {
    const $grid = $container.find('.tape-chart-grid');
    const $banner = $container.find('.tc-preview-banner');
    $banner.prop('hidden', !state.isSamplePreview);

    const dateCols = buildDateColumns(state.startDate, state.days);
    const filteredRooms = state.rooms.filter((room) => {
      if (state.roomType && room.room_type !== state.roomType) return false;
      if (state.roomStatus && room.status !== state.roomStatus) return false;
      return true;
    });

    $grid.empty();
    $grid.css('grid-template-columns', `185px repeat(${dateCols.length}, minmax(76px, 1fr))`);

    // Header row
    $grid.append('<div class="tc-cell tc-header-cell tc-room-cell tc-room-header" role="columnheader">Room</div>');
    dateCols.forEach((col) => {
      const classes = ['tc-cell', 'tc-header-cell'];
      if (col.isToday) classes.push('tc-is-today');
      if (col.isWeekend) classes.push('tc-is-weekend');
      $grid.append(
        `<div class="${classes.join(' ')}" role="columnheader">
          <div>${frappe.utils.escape_html(col.weekday)}</div>
          <div>${frappe.utils.escape_html(col.label)}</div>
        </div>`
      );
    });

    if (!filteredRooms.length) {
      $grid.append(
        `<div class="tc-empty-state" style="grid-column: 1 / -1;">
          ${__('No rooms match the selected filters.')}
        </div>`
      );
      return;
    }

    filteredRooms.forEach((room) => {
      const statusCls = STATUS_CLASS_MAP[room.status] || 'tc-status-available';
      const $roomCell = $(
        `<div class="tc-cell tc-room-cell" role="rowheader">
          <div class="tc-room-title">
            <span>${frappe.utils.escape_html(room.room_number || room.name)}</span>
            <span class="tc-badge ${statusCls}">${frappe.utils.escape_html(room.status || 'Available')}</span>
          </div>
          <div class="tc-room-meta">${frappe.utils.escape_html(room.room_type || '')}</div>
        </div>`
      );
      $grid.append($roomCell);

      dateCols.forEach((col) => {
        const classes = ['tc-cell', 'tc-day-cell'];
        if (col.isToday) classes.push('tc-is-today');
        if (col.isWeekend) classes.push('tc-is-weekend');

        const $cell = $(`<div class="${classes.join(' ')}" role="gridcell"></div>`);
        const res = findReservationForCell(room.name || room.room_number, col.iso);

        if (res) {
          const pillCls = ['tc-booking-pill'];
          if (res.status === 'Checked In') pillCls.push('tc-res-checked-in');
          if (res.status === 'Draft') pillCls.push('tc-res-draft');
          const srcCls = getSourceBadgeClass(res.booking_source);

          const $pill = $(
            `<div class="${pillCls.join(' ')}" tabindex="0" aria-label="${frappe.utils.escape_html(res.traveller_name)}">
              <span class="tc-booking-guest">${frappe.utils.escape_html(res.traveller_name || res.name)}</span>
              <span class="tc-source-badge ${srcCls}">${frappe.utils.escape_html(res.booking_source || 'Direct')}</span>
            </div>`
          );
          $pill.on('click', (e) => {
            e.stopPropagation();
            openReservationActionModal(res);
          });
          $cell.append($pill);
        } else {
          $cell.on('click', () => {
            openNewReservationModal({
              room: room.name || room.room_number,
              room_type: room.room_type,
              check_in_date: col.iso,
              check_out_date: addDays(col.iso, 1),
            });
          });
        }

        $grid.append($cell);
      });
    });
  }

  function loadTapeChartData() {
    const endDate = addDays(state.startDate, state.days);

    Promise.all([
      frappe.call({
        method: 'frappe.client.get_list',
        args: {
          doctype: 'Room Type',
          fields: ['name', 'room_type_name'],
          limit_page_length: 100,
        },
      }),
      frappe.call({
        method: 'frappe.client.get_list',
        args: {
          doctype: 'Room',
          fields: ['name', 'room_number', 'room_type', 'floor', 'status'],
          order_by: 'room_number asc',
          limit_page_length: 200,
        },
      }),
      frappe.call({
        method: 'frappe.client.get_list',
        args: {
          doctype: 'Reservation',
          fields: [
            'name',
            'traveller_name',
            'room',
            'room_type',
            'check_in_date',
            'check_out_date',
            'status',
            'booking_source',
          ],
          filters: [
            ['check_out_date', '>', state.startDate],
            ['check_in_date', '<', endDate],
            ['status', 'not in', ['Cancelled', 'No Show']],
          ],
          limit_page_length: 500,
        },
      }),
    ])
      .then(([rtRes, roomRes, resRes]) => {
        const rooms = (roomRes && roomRes.message) || [];
        const reservations = (resRes && resRes.message) || [];
        const roomTypes = (rtRes && rtRes.message) || [];

        if (!rooms.length && !reservations.length) {
          const sample = getSamplePreviewData(state.startDate);
          state.roomTypes = sample.roomTypes;
          state.rooms = sample.rooms;
          state.reservations = sample.reservations;
          state.isSamplePreview = true;
        } else {
          state.roomTypes = roomTypes;
          state.rooms = rooms;
          state.reservations = reservations;
          state.isSamplePreview = false;
        }

        populateRoomTypeFilter();
        renderGrid();
      })
      .catch(() => {
        const sample = getSamplePreviewData(state.startDate);
        state.roomTypes = sample.roomTypes;
        state.rooms = sample.rooms;
        state.reservations = sample.reservations;
        state.isSamplePreview = true;
        populateRoomTypeFilter();
        renderGrid();
      });
  }

  // Wire controls
  $container.find('#tc-start-date').val(state.startDate).on('change', function () {
    state.startDate = $(this).val() || frappe.datetime.get_today();
    loadTapeChartData();
  });

  $container.find('#tc-days-range').on('change', function () {
    state.days = parseInt($(this).val(), 10) || 14;
    loadTapeChartData();
  });

  $container.find('#tc-room-type').on('change', function () {
    state.roomType = $(this).val() || '';
    renderGrid();
  });

  $container.find('#tc-status-filter').on('change', function () {
    state.roomStatus = $(this).val() || '';
    renderGrid();
  });

  $container.find('.tc-btn-refresh').on('click', () => loadTapeChartData());
  $container.find('.tc-btn-new-res').on('click', () => openNewReservationModal());

  page.set_primary_action(__('New Reservation'), () => openNewReservationModal(), 'add');

  loadTapeChartData();
};
